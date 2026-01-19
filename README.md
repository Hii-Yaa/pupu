# pupu - 和歌山産みかん (Wakayama Mikan)

A Pyxel-based fruit merge game inspired by Suika Game (Watermelon Game).

## Overview

Drop colored circles from the top. When 3 or more circles of the same color touch each other (forming a connected component), they are eliminated and you score points. Chain eliminations for higher scores!

## Features

- Simple physics simulation (gravity, collisions, bounce)
- Color-based elimination system (3+ connected circles)
- Chain scoring system
- Freeze-prevention design with iteration limits
- Game over when balls stack above danger line
- Ship out anytime to finish with current score

## Installation

```bash
pip install -r requirements.txt
```

## How to Play

```bash
python game.py
```

### Controls

- **Mouse Move**: Position where to drop next ball
- **Left Click**: Drop the ball
- **S Key**: Ship out (end game with current score)
- **Q Key**: Quit

### Rules

1. Drop colored circles from the top
2. Same-colored circles that touch each other form groups
3. When a group has 3 or more circles, they disappear
4. Score increases based on number eliminated and chain multiplier
5. Game over if circles stack above the red danger line for too long
6. Press S to ship out and end the game anytime

### Colors

- Red
- Blue
- Yellow
- Green

## Technical Details

This implementation follows the SPEC_BETA_TOUCH3 specification:
- Pyxel-only implementation
- Simple physics with anti-freeze safeguards
- Connected component detection for elimination
- State machine: AIM → DROP → SETTLE → POP_CHECK → POP_ANIM → FALL
- Maximum 160 balls limit
- Configurable parameters in Config class