# Pet Memory Match

This is a two-player terminal memory matching game using the names of my pets - Cordelia the axolotl, Burger and Chacha the bearded dragons, and Yam the leopard gecko. Players take turns choosing two cards. Matching cards stay visible, earn a point, and let that player take another turn.

## Requirements

- Python 3
- No external Python packages are required

## Run the Game

Start the server first:

```bash
python3 server.py -p 8765
```

Start one client in each separate terminal:

```bash
python3 client.py -i server.tomlinson.edu -p 8765
```

For local testing, use `localhost` instead:

```bash
python3 client.py -i localhost -p 8765
```

Each client enters a name after connecting. The game starts when two players join.

## Commands

During your turn, enter two different card positions:

```text
A1 B2
```

Card positions range from `A1` through `B4`.

Type `quit` to leave normally.

## Reconnection

If a player disconnects during an active game, the server keeps the board, scores, and turn for 60 seconds.

To return to the game, run the client again and enter the same name used before disconnecting:

```bash
python3 client.py -i server.tomlinson.edu -p 8765
```

The server restores that player’s session and resumes the game. If the player does not return within 60 seconds, the game ends.

## Command-Line Options

| Program | Option | Meaning |
| --- | --- | --- |
| `server.py` | `-p` or `--port` | Required server listening port |
| `client.py` | `-i` or `--host` | Required server hostname or IP address |
| `client.py` | `-p` or `--port` | Required server port |

## Verify the Code

```bash
python3 -m py_compile client.py server.py game.py protocol.py
```

No output means the files compiled successfully.

## Repository Layout

| File or Folder | Purpose |
| --- | --- |
| `server.py` | Game server, game state, turns, and reconnect handling |
| `client.py` | Terminal game client |
| `game.py` | Board, card, score, and move logic |
| `protocol.py` | JSON message framing and validation |
| `docs/` | Sprint documentation, reports, screenshots, and packet captures |
| `sprint_0_sow.md` | Project statement of work |
| `docs/sprint_1/sprint_1_protocol.md` | Final protocol specification |
| `docs/sprint_1/sprint_1_fsm.md` | Final finite-state-machine specification |
| `docs/sprint_2/sprint_2_concurrency.md` | Final concurrency design |
