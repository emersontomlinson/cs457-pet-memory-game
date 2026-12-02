"""Threaded TCP server for the Pet Memory Match game"""

import argparse
import socket
import threading
import time

from game import PetMemoryGame
from protocol import receive_messages, send_message


GRACE_PERIOD_SECONDS = 60

GAME = PetMemoryGame()
CLIENTS = {}

STATE_LOCK = threading.Lock()
BROADCAST_LOCK = threading.Lock()

GAME_RUNNING = False


def valid_port(value):
    """Validate that a port is in the allowed range"""
    port = int(value)

    if port < 1024 or port > 65535:
        raise argparse.ArgumentTypeError(
            "Port must be between 1024 and 65535"
        )

    return port


def parse_args():
    """Read the required server port"""
    parser = argparse.ArgumentParser(
        description="Pet Memory Match game server"
    )
    parser.add_argument(
        "-p",
        "--port",
        required=True,
        type=valid_port,
        help="Port for the server to listen on",
    )
    return parser.parse_args()


def make_message(message_type, payload):
    """Create a server message that matches the Sprint 1 protocol"""
    return {
        "msg_type": message_type,
        "player_id": "SERVER",
        "payload": payload,
        "timestamp": int(time.time()),
    }


def send_to_client(client, message):
    """Send one complete message without mixing socket bytes"""
    if not client.get("connected") or client.get("socket") is None:
        return

    try:
        with client["send_lock"]:
            send_message(client["socket"], message)
    except OSError:
        pass


def broadcast(message):
    """Send the same update to every connected player"""
    with BROADCAST_LOCK:
        with STATE_LOCK:
            recipients = [
                client
                for client in CLIENTS.values()
                if client.get("connected")
            ]

        for client in recipients:
            send_to_client(client, message)


def players_connected():
    """Return True when both active game players are connected"""
    return all(
        CLIENTS.get(player_id, {}).get("connected", False)
        for player_id in GAME.players
    )


def current_state(revealed=(), message=""):
    """Build a safe board-and-score update for both clients"""
    return {
        "board": GAME.board_view(revealed),
        "scores": GAME.scores.copy(),
        "active_player": GAME.active_player,
        "game_paused": GAME_RUNNING and not players_connected(),
        "message": message,
    }


def send_error(client, code, message):
    """Send a readable error message to one client"""
    send_to_client(
        client,
        make_message(
            "ERROR",
            {
                "code": code,
                "message": message,
            },
        ),
    )


def next_player_id():
    """Return the available player ID without replacing a client"""
    for player_id in ("Player_1", "Player_2"):
        if player_id not in CLIENTS:
            return player_id

    return None


def player_id_for_alias(alias):
    """Find a saved player session by its alias"""
    for player_id, client in CLIENTS.items():
        if client["alias"] == alias:
            return player_id

    return None


def start_game():
    """Shuffle a new board and notify both connected players"""
    global GAME_RUNNING

    with STATE_LOCK:
        GAME.start("Player_1", "Player_2")
        GAME_RUNNING = True

        players = {
            player_id: CLIENTS[player_id]["alias"]
            for player_id in GAME.players
        }

        game_start = make_message(
            "GAME_START",
            {
                "players": players,
                "active_player": GAME.active_player,
            },
        )
        state_update = make_message(
            "STATE_UPDATE",
            current_state(message="Game started. Player_1 goes first."),
        )

    broadcast(game_start)
    broadcast(state_update)


def handle_connect(client_socket, alias):
    """Register a new player or reconnect a saved player session"""
    alias = alias.strip() or "Player"

    with STATE_LOCK:
        returning_player_id = player_id_for_alias(alias)

        if returning_player_id:
            client = CLIENTS[returning_player_id]

            if client["connected"]:
                return None, None, "That player name is already connected", False

            if not GAME_RUNNING:
                return None, None, "There is no active game to resume", False

            client["socket"] = client_socket
            client["send_lock"] = threading.Lock()
            client["connected"] = True

            timer = client.get("disconnect_timer")
            if timer:
                timer.cancel()

            client["disconnect_timer"] = None

            resume_message = make_message(
                "STATE_RESUME",
                {
                    "player_id": returning_player_id,
                    **current_state(
                        message=f"{alias} reconnected. Game resumed."
                    ),
                },
            )
            update_message = make_message(
                "STATE_UPDATE",
                current_state(message=f"{alias} reconnected. Game resumed."),
            )

            return (
                returning_player_id,
                client,
                None,
                (resume_message, update_message),
            )

        if GAME_RUNNING:
            return None, None, "The active game is waiting for a player", False

        player_id = next_player_id()

        if player_id is None:
            return None, None, "The game already has two players", False

        client = {
            "socket": client_socket,
            "alias": alias,
            "send_lock": threading.Lock(),
            "connected": True,
            "disconnect_timer": None,
        }
        CLIENTS[player_id] = client
        player_count = len(CLIENTS)

    if player_count == 1:
        send_to_client(
            client,
            make_message(
                "LOBBY_WAIT",
                {"message": "Waiting for Player 2"},
            ),
        )
    else:
        start_game()

    return player_id, client, None, False


def handle_move(player_id, client, positions):
    """Validate a move, update the game, and broadcast the result"""
    global GAME_RUNNING

    with STATE_LOCK:
        if not GAME_RUNNING:
            error_code = "MALFORMED_MESSAGE"
            error_message = "The game has not started yet"
        elif not players_connected():
            error_code = "PLAYER_DISCONNECTED"
            error_message = "Game is paused while a player reconnects"
        else:
            error_code = GAME.validate_move(player_id, positions)

            if error_code == "NOT_YOUR_TURN":
                error_message = "It is not your turn"
            elif error_code == "INVALID_POSITION":
                error_message = "Choose positions from A1 through B4"
            elif error_code == "DUPLICATE_POSITION":
                error_message = "Choose two different card positions"
            elif error_code == "CARD_ALREADY_MATCHED":
                error_message = "One of those cards is already matched"
            elif error_code == "MALFORMED_MESSAGE":
                error_message = "Choose exactly two card positions"
            else:
                error_message = ""

        if error_code:
            result = None
        else:
            result = GAME.evaluate_move(player_id, positions)

            revealed_update = make_message(
                "STATE_UPDATE",
                current_state(
                    revealed=result["revealed"],
                    message="Cards revealed.",
                ),
            )

            if result["game_over"]:
                GAME_RUNNING = False
                scores = GAME.scores.copy()

                if scores["Player_1"] == scores["Player_2"]:
                    outcome = "tie"
                    winner = None
                    reason = "The game ended in a tie"
                else:
                    outcome = "win"
                    winner = max(scores, key=scores.get)
                    reason = f"{winner} found the most pairs"

                game_over = make_message(
                    "GAME_OVER",
                    {
                        "outcome": outcome,
                        "winner": winner,
                        "final_scores": scores,
                        "reason": reason,
                    },
                )
            else:
                game_over = None

    if error_code:
        send_error(client, error_code, error_message)
        return

    broadcast(revealed_update)

    if result["is_match"]:
        update = make_message(
            "STATE_UPDATE",
            current_state(message=f"{player_id} found a match."),
        )
        broadcast(update)

    elif not result["game_over"]:
        time.sleep(2)

        with STATE_LOCK:
            hidden_update = make_message(
                "STATE_UPDATE",
                current_state(
                    message=f"No match. {GAME.active_player}'s turn.",
                ),
            )

        broadcast(hidden_update)

    if game_over:
        broadcast(game_over)


def expire_disconnected_player(player_id):
    """End a paused game only after its reconnect grace period expires"""
    global GAME_RUNNING

    with STATE_LOCK:
        client = CLIENTS.get(player_id)

        if (
            not GAME_RUNNING
            or client is None
            or client.get("connected")
        ):
            return

        remaining_clients = [
            saved_client
            for saved_client in CLIENTS.values()
            if saved_client.get("connected")
        ]
        scores = GAME.scores.copy()
        GAME_RUNNING = False

        game_over = make_message(
            "GAME_OVER",
            {
                "outcome": "disconnect_timeout",
                "winner": None,
                "final_scores": scores,
                "reason": "The reconnect grace period expired",
            },
        )

        CLIENTS.clear()

    for remaining_client in remaining_clients:
        send_to_client(remaining_client, game_over)


def remove_client(player_id, client_socket):
    """Mark an active player disconnected and preserve the game state"""
    with STATE_LOCK:
        client = CLIENTS.get(player_id)

        if client is None or client.get("socket") is not client_socket:
            return

        if not GAME_RUNNING:
            del CLIENTS[player_id]
            return

        client["connected"] = False
        client["socket"] = None

        disconnect_timer = threading.Timer(
            GRACE_PERIOD_SECONDS,
            expire_disconnected_player,
            args=(player_id,),
        )
        disconnect_timer.daemon = True
        client["disconnect_timer"] = disconnect_timer

        update_message = make_message(
            "STATE_UPDATE",
            current_state(
                message=(
                    f"{client['alias']} disconnected. "
                    "Waiting up to 60 seconds for reconnection."
                ),
            ),
        )

    disconnect_timer.start()
    print(
        f"{player_id} disconnected. "
        f"Keeping game state for {GRACE_PERIOD_SECONDS} seconds."
    )
    broadcast(update_message)


def handle_client(client_socket, client_address):
    """Receive and handle messages for one connected client"""
    buffer = b""
    player_id = None
    client = None

    print(f"Client connected from {client_address}")

    try:
        while True:
            messages, buffer = receive_messages(client_socket, buffer)

            if messages is None:
                break

            for message in messages:
                if not isinstance(message, dict):
                    if client:
                        send_error(
                            client,
                            "MALFORMED_MESSAGE",
                            "Message must be a JSON object",
                        )
                    continue

                message_type = message.get("msg_type")
                payload = message.get("payload", {})

                if not isinstance(payload, dict):
                    if client:
                        send_error(
                            client,
                            "MALFORMED_MESSAGE",
                            "Payload must be a JSON object",
                        )
                    continue

                if message_type == "CONNECT" and player_id is None:
                    alias = payload.get("alias", "Player")
                    result = handle_connect(client_socket, alias)
                    player_id, client, error, reconnect_data = result

                    if error:
                        send_message(
                            client_socket,
                            make_message(
                                "ERROR",
                                {
                                    "code": "CONNECT_FAILED",
                                    "message": error,
                                },
                            ),
                        )
                        return

                    if reconnect_data:
                        resume_message, update_message = reconnect_data
                        send_to_client(client, resume_message)
                        broadcast(update_message)
                        print(f"{player_id} reconnected as {alias}")
                    else:
                        print(f"{player_id} joined as {alias}")

                elif message_type == "MOVE" and player_id:
                    handle_move(
                        player_id,
                        client,
                        payload.get("positions"),
                    )

                elif message_type == "DISCONNECT":
                    return

                elif player_id:
                    send_error(
                        client,
                        "MALFORMED_MESSAGE",
                        "Unknown or invalid message",
                    )

    except (ConnectionResetError, ValueError, OSError) as error:
        print(f"Client error from {client_address}: {error}")

    finally:
        if player_id:
            remove_client(player_id, client_socket)

        client_socket.close()
        print(f"Client disconnected: {client_address}")


def main():
    """Start the listening socket and accept client connections"""
    args = parse_args()

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server_socket:
        server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server_socket.bind(("0.0.0.0", args.port))
        server_socket.listen()

        print(f"Pet Memory Match server listening on port {args.port}")
        print("Waiting for players")

        while True:
            client_socket, client_address = server_socket.accept()

            client_thread = threading.Thread(
                target=handle_client,
                args=(client_socket, client_address),
                daemon=True,
            )
            client_thread.start()


if __name__ == "__main__":
    main()