# Sprint 5 Report

## Part A: Testing

### Link Condition

The link between ET-R1 Gi0/3 and ET-Server eth0 used:

- 150 ms latency
- 20 ms jitter
- 8% packet loss

![Link condition](sprint_5_link_condition.png)

### Degraded Network Capture

I captured the active gameplay on the impaired server link.

Retransmitted TCP game packets:

```text
tcp.analysis.retransmission
```

![Retransmissions](sprint_5_retransmissions.png)
Frames 80, 97, and 133 are TCP retransmissions of game traffic from the server. These repeated packets show TCP resending updates after packets were lost on the impaired link.

Duplicate ACKs caused by missing or out-of-order packets:

```text
tcp.analysis.duplicate_ack
```

![Duplicate ACKs](sprint_5_duplicate_acks.png)
Frame 18 is a duplicate ACK with SACK information. It shows the receiving client reporting a gap in the TCP data it received.

Acknowledgments delayed more than 100 ms:

```text
tcp.analysis.ack_rtt > 0.1
```

![Delay](sprint_5_delay.png)
Frames 14 through 18 show a delayed acknowledgment while the impaired link was active. The delay is consistent with the configured 150 ms latency, 20 ms jitter, and packet loss.

### Disconnect and Reconnect

Client 1 disconnected during a game, and the server kept the board, scores, and turn in memory for 60 seconds while the game was paused.

![Paused game](sprint_5_reconnect_client2.png)

Client 1 reconnected with the same username as it started with and the server restored the saved session and gameplay continued.

![State resume](sprint_5_state_resume.png)

The restored game kept Player 1's score and the matched Burger pair after reconnection.

![Preserved game state](sprint_5_reconnect_preserved_state.png)

The server log confirms it preserved the state and recognized the returning player.

![Server log](sprint_5_server_reconnect.png)

## Part B: Architecture

### Threads vs. Selectors

Because the server uses one worker thread for each connected client, it was a good fit for this game since it supports only two players. Each client can wait for messages without blocking the other client or the server’s main accept loop.

Threads have some overhead and require locks because both worker threads can access the same game state. `selectors` could handle more connections with fewer threads, but would make the game state, reconnect sessions, and message handling more complex. For this small two-player game, threads are easier to understand and maintain.

### Locks and State Isolation

`STATE_LOCK` protects the board, scores, active turn, game status, and player sessions. `BROADCAST_LOCK` prevents two game updates from broadcasting at the same time. Each client also has a `send_lock` so messages are not mixed together on one socket.

The server only holds `STATE_LOCK` while checking or changing shared game state. For a non-matching move, it sends the revealed cards, waits two seconds outside the lock, then locks the state again to hide the cards and switch turns. This avoids blocking the other client while the cards are displayed.

### Libraries

| Library | Why it is used |
| --- | --- |
| `socket` | Creates TCP connections between clients and the server |
| `threading` | Runs one worker thread per client and provides locks |
| `argparse` | Reads and validates command-line host and port options |
| `json` | Encodes and decodes structured protocol messages |
| `sys` | Returns clear client exit status codes |
| `time` | Adds timestamps and manages the reconnect grace period |
| `random` | Shuffles the memory cards at game start |

### Roadblocks and Improvements

The main challenge was changing disconnect behavior from an immediate forfeit to stateful reconnection. The server now keeps the player alias, board, scores, and active turn for 60 seconds. A player reconnects by entering the same name, and the server sends `STATE_RESUME`.

The impaired link also caused real retransmissions and duplicate ACKs during gameplay. This showed why the game server needs to preserve state instead of ending the game immediately when a connection drops.

A future version could use a secure session token instead of a player name and use an event-driven design if it needed to support more than two players.
