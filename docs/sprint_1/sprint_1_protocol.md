# Pet Memory Match Protocol

## Format

- **Transport:** TCP
- **Message format:** UTF-8 JSON
- **Framing:** Every JSON message ends with `\n`

TCP is a stream, so the receiver keeps incoming bytes in a buffer and parses a message only when it finds `\n`.

```text
{"msg_type":"CONNECT","player_id":"UNASSIGNED","payload":{"alias":"Emerson"},"timestamp":1790000000}\n
```

Every message has `msg_type` (string), `player_id` (string), `payload` (object), and `timestamp` (integer).

## Messages

| Type | Direction | Purpose | Payload fields |
| --- | --- | --- | --- |
| `CONNECT` | Client → Server | Join a new game or restore a disconnected session | `alias`: string |
| `LOBBY_WAIT` | Server → Client | Wait for Player 2 | `message`: string |
| `GAME_START` | Server → Both Clients | Start the game and assign players | `players`: object, `active_player`: string |
| `MOVE` | Client → Server | Select two cards | `positions`: array of two different positions from `A1`–`B4` |
| `STATE_UPDATE` | Server → Both Clients | Send the current game state | `board`: object, `scores`: object, `active_player`: string, `game_paused`: boolean, `message`: string |
| `STATE_RESUME` | Server → Reconnected Client | Restore a saved player session | `player_id`: string, `board`: object, `scores`: object, `active_player`: string, `game_paused`: boolean, `message`: string |
| `ERROR` | Server → Client | Reject a bad request | `code`: string, `message`: string |
| `DISCONNECT` | Client → Server | Leave the game | `reason`: string |
| `GAME_OVER` | Server → Both Clients | Send the final result | `outcome`: string, `winner`: string or `null`, `final_scores`: object, `reason`: string |

## Sample Payloads

```text
CONNECT: {"alias":"Emerson"}
LOBBY_WAIT: {"message":"Waiting for Player 2"}
GAME_START: {"players":{"Player_1":"Emerson","Player_2":"Opponent"},"active_player":"Player_1"}
MOVE: {"positions":["A1","B2"]}
STATE_UPDATE: {"board":{"A1":"Cordelia","A2":"HIDDEN","A3":"HIDDEN","A4":"HIDDEN","B1":"HIDDEN","B2":"Cordelia","B3":"HIDDEN","B4":"HIDDEN"},"scores":{"Player_1":1,"Player_2":0},"active_player":"Player_1","game_paused":false,"message":"Player_1 found a match."}
STATE_RESUME: {"player_id":"Player_1","board":{"A1":"Cordelia","A2":"HIDDEN","A3":"HIDDEN","A4":"HIDDEN","B1":"HIDDEN","B2":"Cordelia","B3":"HIDDEN","B4":"HIDDEN"},"scores":{"Player_1":1,"Player_2":0},"active_player":"Player_1","game_paused":false,"message":"Emerson reconnected. Game resumed."}
ERROR: {"code":"NOT_YOUR_TURN","message":"It is Player_1's turn."}
DISCONNECT: {"reason":"user_exit"}
GAME_OVER: {"outcome":"tie","winner":null,"final_scores":{"Player_1":2,"Player_2":2},"reason":"Both players found the same number of pairs"}
```

## Disconnects and Reconnection

- A client can send `DISCONNECT` before closing its socket.
- TCP EOF or a socket error also counts as a disconnect.
- During an active game, the server keeps the disconnected player’s board, score, turn, and alias for 60 seconds.
- The game pauses while either player is disconnected. `STATE_UPDATE` includes `"game_paused": true`.
- To reconnect, the player runs the client again and enters the same alias.
- The server sends `STATE_RESUME` to the returning player and sends a `STATE_UPDATE` to both players.
- If the player does not return within 60 seconds, the server sends `GAME_OVER` with the reason `"The reconnect grace period expired"`.
- A lobby disconnect removes that player and returns the server to waiting for players.