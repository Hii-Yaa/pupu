"""
和歌山産みかん（β / Touch-3 消去版・Pyxel Only）
Pyxel-based fruit merge game with physics and elimination mechanics
"""
import pyxel
import math
import random
from enum import Enum
from collections import deque


class Config:
    """Game configuration parameters"""
    # Screen
    SCREEN_WIDTH = 160
    SCREEN_HEIGHT = 180

    # Play area
    WALL_LEFT = 20
    WALL_RIGHT = 140
    FLOOR_Y = 170
    GAMEOVER_LINE_Y = 30

    # Ball properties
    BALL_RADIUS = 5
    COLORS = [8, 12, 10, 11]  # Red, Blue, Yellow, Green (Pyxel colors)
    COLOR_NAMES = ["Red", "Blue", "Yellow", "Green"]

    # Physics
    GRAVITY = 300.0
    RESTITUTION_WALL = 0.3
    RESTITUTION_FLOOR = 0.2
    FRICTION_FLOOR = 0.8
    RESTITUTION_BALL = 0.2
    DAMPING = 0.998

    # Collision detection
    COLLISION_EPS = 0.5
    TOUCH_EPS = 0.5
    MAX_SOLVE_ITERS = 12

    # Game limits
    MAX_BALLS = 160
    GRACE_MS = 2000

    # Scoring
    BASE_POINT = 10

    # State timing
    SETTLE_FRAMES = 30
    POP_ANIM_FRAMES = 15
    FALL_FRAMES = 20
    NO_POP_CHAIN_RESET = 10


class GameState(Enum):
    """Game state machine states"""
    AIM = "aim"
    DROP = "drop"
    SETTLE = "settle"
    POP_CHECK = "pop_check"
    POP_ANIM = "pop_anim"
    FALL = "fall"
    GAME_OVER = "game_over"
    SHIP_OUT = "ship_out"


class Ball:
    """Circle object with physics properties"""
    def __init__(self, x, y, color_id):
        self.x = float(x)
        self.y = float(y)
        self.vx = 0.0
        self.vy = 0.0
        self.color_id = color_id
        self.radius = Config.BALL_RADIUS
        self.settled = False

    def update(self, dt):
        """Apply gravity and update position"""
        self.vy += Config.GRAVITY * dt
        self.x += self.vx * dt
        self.y += self.vy * dt

        # Apply damping
        self.vx *= Config.DAMPING
        self.vy *= Config.DAMPING

    def is_moving(self):
        """Check if ball is still moving significantly"""
        speed_sq = self.vx * self.vx + self.vy * self.vy
        return speed_sq > 1.0


class Game:
    """Main game class"""
    def __init__(self):
        # Initialize Pyxel
        pyxel.init(Config.SCREEN_WIDTH, Config.SCREEN_HEIGHT, title="Wakayama Mikan")

        # Game state
        self.state = GameState.AIM
        self.state_timer = 0

        # Balls
        self.balls = []
        self.next_color = self._random_color()
        self.aim_x = Config.SCREEN_WIDTH // 2
        self.dropping_ball = None

        # Score
        self.score = 0
        self.chain = 0
        self.no_pop_frames = 0

        # Danger tracking
        self.danger_start_time = None

        # Pop animation
        self.pop_positions = []

        # Start game loop
        pyxel.run(self.update, self.draw)

    def _random_color(self):
        """Get random color ID"""
        return random.randint(0, len(Config.COLORS) - 1)

    def _chain_multiplier(self, chain):
        """Calculate chain multiplier"""
        return 2 ** max(0, chain - 1)

    def update(self):
        """Main update loop"""
        dt = 1.0 / 30.0  # Fixed timestep

        # Handle input
        if pyxel.btnp(pyxel.KEY_Q):
            pyxel.quit()

        if pyxel.btnp(pyxel.KEY_S) and self.state != GameState.GAME_OVER:
            self.state = GameState.SHIP_OUT

        # Update state machine
        if self.state == GameState.AIM:
            self._update_aim()
        elif self.state == GameState.DROP:
            self._update_drop(dt)
        elif self.state == GameState.SETTLE:
            self._update_settle(dt)
        elif self.state == GameState.POP_CHECK:
            self._update_pop_check()
        elif self.state == GameState.POP_ANIM:
            self._update_pop_anim()
        elif self.state == GameState.FALL:
            self._update_fall(dt)
        elif self.state == GameState.GAME_OVER:
            pass
        elif self.state == GameState.SHIP_OUT:
            pass

        self.state_timer += 1

    def _update_aim(self):
        """Update AIM state - waiting for player to drop next ball"""
        # Move aim position with mouse
        self.aim_x = pyxel.mouse_x
        self.aim_x = max(Config.WALL_LEFT + Config.BALL_RADIUS,
                        min(self.aim_x, Config.WALL_RIGHT - Config.BALL_RADIUS))

        # Drop ball on click
        if pyxel.btnp(pyxel.MOUSE_BUTTON_LEFT):
            if len(self.balls) < Config.MAX_BALLS:
                self.dropping_ball = Ball(self.aim_x, Config.GAMEOVER_LINE_Y - 10, self.next_color)
                self.balls.append(self.dropping_ball)
                self.next_color = self._random_color()
                self.state = GameState.DROP
                self.state_timer = 0

    def _update_drop(self, dt):
        """Update DROP state - ball is falling"""
        # Update all balls
        for ball in self.balls:
            ball.update(dt)

        # Solve collisions
        self._solve_collisions()

        # Check if dropping ball has settled
        if self.dropping_ball:
            if self.dropping_ball.y + Config.BALL_RADIUS >= Config.FLOOR_Y - 1:
                self.state = GameState.SETTLE
                self.state_timer = 0
                self.dropping_ball = None
            else:
                # Check collision with other balls
                for other in self.balls:
                    if other == self.dropping_ball:
                        continue
                    dist = self._distance(self.dropping_ball, other)
                    if dist <= 2 * Config.BALL_RADIUS + Config.COLLISION_EPS:
                        self.state = GameState.SETTLE
                        self.state_timer = 0
                        self.dropping_ball = None
                        break

    def _update_settle(self, dt):
        """Update SETTLE state - waiting for balls to stabilize"""
        # Update all balls
        for ball in self.balls:
            ball.update(dt)

        # Solve collisions
        self._solve_collisions()

        # Check if settled or timeout
        if self.state_timer > Config.SETTLE_FRAMES:
            self.state = GameState.POP_CHECK
            self.state_timer = 0

    def _update_pop_check(self):
        """Update POP_CHECK state - check for elimination"""
        pop_set = self._find_pop_candidates()

        if pop_set:
            # Store positions for animation
            self.pop_positions = [(self.balls[i].x, self.balls[i].y) for i in pop_set]

            # Calculate score
            k = len(pop_set)
            self.chain += 1
            add_score = k * Config.BASE_POINT * self._chain_multiplier(self.chain)
            self.score += add_score

            # Remove balls (in reverse order to maintain indices)
            for i in sorted(pop_set, reverse=True):
                del self.balls[i]

            self.no_pop_frames = 0
            self.state = GameState.POP_ANIM
            self.state_timer = 0
        else:
            # No pop, increment no_pop counter
            self.no_pop_frames += 1
            if self.no_pop_frames >= Config.NO_POP_CHAIN_RESET:
                self.chain = 0

            # Check game over condition
            if self._check_danger():
                if self.danger_start_time is None:
                    self.danger_start_time = pyxel.frame_count
                elif (pyxel.frame_count - self.danger_start_time) * (1000/30) >= Config.GRACE_MS:
                    self.state = GameState.GAME_OVER
                    return
            else:
                self.danger_start_time = None

            # Go back to AIM
            self.state = GameState.AIM
            self.state_timer = 0

    def _update_pop_anim(self):
        """Update POP_ANIM state - show elimination animation"""
        if self.state_timer > Config.POP_ANIM_FRAMES:
            self.pop_positions = []
            self.state = GameState.FALL
            self.state_timer = 0

    def _update_fall(self, dt):
        """Update FALL state - let balls fall after elimination"""
        # Update all balls
        for ball in self.balls:
            ball.update(dt)

        # Solve collisions
        self._solve_collisions()

        # Check if stable or timeout
        if self.state_timer > Config.FALL_FRAMES:
            self.state = GameState.POP_CHECK
            self.state_timer = 0

    def _solve_collisions(self):
        """Solve all collisions with iteration limit"""
        for _ in range(Config.MAX_SOLVE_ITERS):
            # Wall collisions
            for ball in self.balls:
                self._check_wall_collision(ball)
                self._check_floor_collision(ball)

            # Ball-ball collisions
            for i in range(len(self.balls)):
                for j in range(i + 1, len(self.balls)):
                    self._check_ball_collision(self.balls[i], self.balls[j])

    def _check_wall_collision(self, ball):
        """Check and resolve wall collision"""
        if ball.x - ball.radius < Config.WALL_LEFT:
            ball.x = Config.WALL_LEFT + ball.radius
            ball.vx *= -Config.RESTITUTION_WALL
        elif ball.x + ball.radius > Config.WALL_RIGHT:
            ball.x = Config.WALL_RIGHT - ball.radius
            ball.vx *= -Config.RESTITUTION_WALL

    def _check_floor_collision(self, ball):
        """Check and resolve floor collision"""
        if ball.y + ball.radius > Config.FLOOR_Y:
            ball.y = Config.FLOOR_Y - ball.radius
            ball.vy *= -Config.RESTITUTION_FLOOR
            ball.vx *= Config.FRICTION_FLOOR

    def _check_ball_collision(self, ball1, ball2):
        """Check and resolve ball-ball collision"""
        dx = ball2.x - ball1.x
        dy = ball2.y - ball1.y
        dist = math.sqrt(dx * dx + dy * dy)

        if dist < 0.001:
            # Avoid division by zero
            dx, dy = 1.0, 0.0
            dist = 1.0

        min_dist = 2 * Config.BALL_RADIUS + Config.COLLISION_EPS

        if dist < min_dist:
            # Normalize
            nx = dx / dist
            ny = dy / dist

            # Push apart
            overlap = min_dist - dist
            push = overlap * 0.5
            ball1.x -= nx * push
            ball1.y -= ny * push
            ball2.x += nx * push
            ball2.y += ny * push

            # Apply velocity response (weak)
            relative_vx = ball2.vx - ball1.vx
            relative_vy = ball2.vy - ball1.vy
            dot = relative_vx * nx + relative_vy * ny

            if dot < 0:
                impulse = dot * Config.RESTITUTION_BALL
                ball1.vx -= nx * impulse
                ball1.vy -= ny * impulse
                ball2.vx += nx * impulse
                ball2.vy += ny * impulse

    def _distance(self, ball1, ball2):
        """Calculate distance between two balls"""
        dx = ball2.x - ball1.x
        dy = ball2.y - ball1.y
        return math.sqrt(dx * dx + dy * dy)

    def _find_pop_candidates(self):
        """Find balls to eliminate using connected components"""
        if not self.balls:
            return set()

        pop_set = set()

        # For each color
        for color_id in range(len(Config.COLORS)):
            # Get all balls of this color
            color_indices = [i for i, ball in enumerate(self.balls) if ball.color_id == color_id]

            if len(color_indices) < 3:
                continue

            # Build contact graph for this color
            adj = {i: set() for i in color_indices}
            for i in range(len(color_indices)):
                for j in range(i + 1, len(color_indices)):
                    idx_i = color_indices[i]
                    idx_j = color_indices[j]
                    dist = self._distance(self.balls[idx_i], self.balls[idx_j])
                    if dist <= 2 * Config.BALL_RADIUS + Config.TOUCH_EPS:
                        adj[idx_i].add(idx_j)
                        adj[idx_j].add(idx_i)

            # Find connected components using BFS
            visited = set()
            for start_idx in color_indices:
                if start_idx in visited:
                    continue

                # BFS to find component
                component = set()
                queue = deque([start_idx])
                component.add(start_idx)
                visited.add(start_idx)

                while queue:
                    current = queue.popleft()
                    for neighbor in adj[current]:
                        if neighbor not in visited:
                            visited.add(neighbor)
                            component.add(neighbor)
                            queue.append(neighbor)

                # If component size >= 3, add to pop set
                if len(component) >= 3:
                    pop_set.update(component)

        return pop_set

    def _check_danger(self):
        """Check if any ball is above danger line"""
        for ball in self.balls:
            if ball.y - ball.radius < Config.GAMEOVER_LINE_Y:
                return True
        return False

    def draw(self):
        """Draw everything"""
        pyxel.cls(0)

        # Draw walls and floor
        pyxel.rect(Config.WALL_LEFT, 0, 1, Config.FLOOR_Y, 7)
        pyxel.rect(Config.WALL_RIGHT, 0, 1, Config.FLOOR_Y, 7)
        pyxel.rect(Config.WALL_LEFT, Config.FLOOR_Y, Config.WALL_RIGHT - Config.WALL_LEFT, 1, 7)

        # Draw danger line
        pyxel.line(Config.WALL_LEFT, Config.GAMEOVER_LINE_Y,
                  Config.WALL_RIGHT, Config.GAMEOVER_LINE_Y, 8)

        # Draw balls
        for ball in self.balls:
            color = Config.COLORS[ball.color_id]
            pyxel.circ(int(ball.x), int(ball.y), ball.radius, color)

        # Draw pop animation
        for x, y in self.pop_positions:
            frame_ratio = self.state_timer / Config.POP_ANIM_FRAMES
            size = int(Config.BALL_RADIUS * (1 + frame_ratio))
            pyxel.circb(int(x), int(y), size, 7)

        # Draw next ball preview
        if self.state == GameState.AIM:
            preview_color = Config.COLORS[self.next_color]
            pyxel.circ(self.aim_x, Config.GAMEOVER_LINE_Y - 10, Config.BALL_RADIUS, preview_color)
            pyxel.circb(self.aim_x, Config.GAMEOVER_LINE_Y - 10, Config.BALL_RADIUS, 7)

        # Draw UI
        pyxel.text(5, 5, f"SCORE:{self.score}", 7)
        if self.chain > 0:
            pyxel.text(5, 12, f"CHAIN:{self.chain}", 10)

        # Draw state
        if self.state == GameState.GAME_OVER:
            pyxel.rect(30, 70, 100, 30, 5)
            pyxel.text(45, 80, "GAME OVER", 8)
            pyxel.text(35, 90, f"SCORE:{self.score}", 7)
        elif self.state == GameState.SHIP_OUT:
            pyxel.rect(30, 70, 100, 30, 5)
            pyxel.text(40, 80, "SHIPPED OUT", 11)
            pyxel.text(35, 90, f"SCORE:{self.score}", 7)


if __name__ == "__main__":
    Game()
