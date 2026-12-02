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

The server log confirms it preserved the state and recognized the returning player.

![Server log](sprint_5_server_reconnect.png)

## Part B: Architecture

### Threads vs. Selectors

The server uses one thread for each client. Because there can only be two players, threading is simple and lets both clients wait for messages at the same time.

Locks protect the board, scores, turn, and player sessions. `selectors` could use fewer threads in a larger server, but would make shared game state and reconnection more complex.

### Libraries

| Library | Use |
| --- | --- |
| `socket` | TCP client and server connections |
| `threading` | One server thread per client and locks |
| `argparse` | Command-line host and port options |
| `json` | Protocol message encoding |
| `sys` | Client exit status |
| `time` | Timestamps and reconnect timing |
| `random` | Card shuffling |

### Retrospective

**What went well:** The server-controlled game state kept both clients synchronized easily and the reconnect feature preserved the game after a dropped client connection.

**What could improve:** This is a fairly simple game, a larger game could use session tokens instead of player usernames and build into something more complex. 
