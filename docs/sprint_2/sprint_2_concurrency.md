# Pet Memory Match Concurrency Design

## Concurrency Model

The server uses Python multi-threading by creating one worker thread for each connected client, so both players can send and receive messages without blocking each other.

This project has only two players, so threads are simpler than using `selectors`.

## Locks

Server Locks:

- `STATE_LOCK` protects the board, scores, active turn, game status, and saved player sessions
- `BROADCAST_LOCK` prevents two game updates from broadcasting at the same time
- Each client has a `send_lock` so messages sent to that socket do not mix together

A move is checked and applied while holding `STATE_LOCK`. The server copies the needed state before broadcasting, so it does not hold the game-state lock while sending data over the network.

For a non-matching pair, the server sends the revealed-card update, waits two seconds outside `STATE_LOCK`, then locks the state again to hide the cards and switch turns, which lets the other client continue receiving messages while the cards are visible.

## Connection Lifecycle

1. The server starts a listening socket and waits for clients.
2. When a client connects, the server creates a client record with its alias, socket, send lock, and connection status.
3. A worker thread receives messages for that client.
4. When two players are connected, the server starts the game.
5. If a player disconnects during an active game, the server marks that player as disconnected instead of deleting the session.
6. The server keeps the board, scores, active turn, and alias for 60 seconds.
7. The game pauses until the player reconnects with the same alias.
8. The server attaches the new socket to the saved player session and sends `STATE_RESUME`.
9. If the player does not reconnect within 60 seconds, the server sends `GAME_OVER` and clears the game state.

## Turn and Score Updates

```mermaid
sequenceDiagram
    autonumber
    actor Player1 as Player 1
    participant Server as Game Server
    actor Player2 as Player 2

    Player1->>Server: MOVE (A1, B2)
    Note over Server: Lock game state and validate turn and card positions

    alt Matching cards
        Note over Server: Keep cards visible, add one point, and keep the same turn
        Server-->>Player1: STATE_UPDATE
        Server-->>Player2: STATE_UPDATE
    else Non-matching cards
        Server-->>Player1: STATE_UPDATE with revealed cards
        Server-->>Player2: STATE_UPDATE with revealed cards
        Note over Server: Wait two seconds outside the state lock
        Note over Server: Hide cards and switch turns
        Server-->>Player1: STATE_UPDATE
        Server-->>Player2: STATE_UPDATE
    else Invalid or out-of-turn move
        Server-->>Player1: ERROR
    end
```

## Reconnect Flow

```mermaid
sequenceDiagram
    participant Player1
    participant Server
    participant Player2

    Player1-xServer: TCP disconnect
    Note over Server: Save Player 1 session and start 60-second timer
    Server-->>Player2: STATE_UPDATE with game_paused true

    Player1->>Server: CONNECT with same alias
    Note over Server: Attach new socket to saved Player 1 session
    Server-->>Player1: STATE_RESUME
    Server-->>Player2: STATE_UPDATE with game_paused false
```

## Trade-Offs

Threading has a small amount of overhead and needs locks to protect shared state. For two players, that cost is low and the code is easy to understand.

`selectors` could handle many client connections with fewer threads, but it would make session recovery and shared game-state updates more complex. The threaded design is a good fit for this two-player game.