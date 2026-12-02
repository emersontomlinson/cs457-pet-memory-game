# CS 457 Project Statement of Work

**Student Name:** Emerson Tomlinson  
**Course:** CS 457 - Computer Networks  
**Project:** Pet Memory Match  
**Server Domain:** `server.tomlinson.edu`

## Project Overview

Pet Memory Match is a two-player terminal-based memory game based on my pet's names. The server creates eight hidden cards containing two cards for each pet: Cordelia, Yam, Burger, and ChaCha.

Players take turns choosing two hidden card positions. If the cards match, that player earns one point and takes another turn. If the cards do not match, the cards are hidden and the other player takes a turn.

The game ends after all four matching pairs are found. The player with the most pairs wins. If both players have the same score, the game ends in a tie.

## Game Scope

- Two players
- Terminal-based Python program
- TCP client-server architecture
- Server controls the board, scores, turns, and game results
- Clients connect through the CML network using `server.tomlinson.edu`

## Network Design

The CML topology uses one router, two clients, and one game server.

| Node | Network Address | Purpose |
| --- | --- | --- |
| ET-Client1 | DHCP on `192.168.10.0/24` | Player client |
| ET-Client2 | DHCP on `192.168.11.0/24` | Player client |
| ET-Server | `192.168.20.100/24` | Game server |
| ET-R1 Gi0/1 | `192.168.10.1` | Client 1 gateway and DHCP |
| ET-R1 Gi0/2 | `192.168.11.1` | Client 2 gateway and DHCP |
| ET-R1 Gi0/3 | `192.168.20.1` | Server gateway |

ET-R1 provides DHCP for both client networks and DNS resolution for `server.tomlinson.edu`.

## Application Protocol

The game uses TCP with UTF-8 JSON messages. Each JSON message ends with a newline character so the receiver can identify complete messages.

The main message types are:

- `CONNECT`
- `LOBBY_WAIT`
- `GAME_START`
- `MOVE`
- `STATE_UPDATE`
- `STATE_RESUME`
- `ERROR`
- `DISCONNECT`
- `GAME_OVER`

The full protocol specification is in `docs/sprint_1_protocol.md`.

## Server Design

The server uses one thread per client. Locks protect the shared board, scores, active turn, client sessions, and outgoing messages.

If a player disconnects during a game, the server pauses the game and keeps the board, scores, turn, and player alias for 60 seconds. The player can reconnect by entering the same name. If the player does not return during that time, the server ends the game.

The full concurrency design is in `sprint_2_concurrency.md`.

## Development and Testing

The project was developed in Python and tested locally and in Cisco Modeling Labs.

Testing included:

- Two-player gameplay
- Valid and invalid moves
- Turn enforcement
- Match and score updates
- DNS resolution of `server.tomlinson.edu`
- Client disconnect and reconnect recovery
- Gameplay under network latency, jitter, and packet loss