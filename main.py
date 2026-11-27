import math
import random
import struct
import tempfile
import wave
from kivy.app import App
from kivy.clock import Clock
from kivy.core.audio import SoundLoader
from kivy.core.window import Window
from kivy.graphics import Color, Ellipse, Rectangle, Triangle
from kivy.uix.label import Label
from kivy.uix.widget import Widget


def generate_tone(filename, freq_start, freq_end, duration, volume=0.25):
    sample_rate = 22050
    num_samples = int(sample_rate * duration)
    with wave.open(filename, "w") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(sample_rate)
        for i in range(num_samples):
            t = float(i) / sample_rate
            progress = float(i) / num_samples
            freq = freq_start + (freq_end - freq_start) * progress
            val = math.sin(2.0 * math.pi * freq * t) * volume * (1.0 - progress)
            packed = struct.pack("<h", int(val * 32767.0))
            wav_file.writeframesraw(packed)


class SpaceGamePro(Widget):

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.setup_sounds()

        self.score = 0
        self.level = 1
        self.lives = 3
        self.game_over = False
        self.base_enemy_speed = 3.0
        self.shot_timer = 0

        self.triple_shot_timer = 0
        self.shield_timer = 0

        self.player_x = Window.width / 2
        self.player_y = 90
        self.player_size = 32
        self.touch_active = False

        # تفعيل كيبورد الكمبيوتر مع اللمس
        self.keys_pressed = set()
        self._keyboard = Window.request_keyboard(self._keyboard_closed, self)
        if self._keyboard:
            self._keyboard.bind(on_key_down=self._on_key_down)
            self._keyboard.bind(on_key_up=self._on_key_up)

        self.bullets = []
        self.enemies = []
        self.particles = []
        self.powerups = []
        self.stars = [
            {
                "x": random.randint(0, max(100, int(Window.width))),
                "y": random.randint(0, max(100, int(Window.height))),
                "speed": random.uniform(1.0, 3.5),
                "size": random.randint(2, 4),
            }
            for _ in range(45)
        ]

        self.boss = None
        self.last_boss_level = 0

        self.hud_label = Label(
            text="Score: 0  |  Lvl: 1  |  ♥♥♥",
            font_size="19sp",
            bold=True,
            pos=(Window.width / 2 - 140, Window.height - 65),
        )
        self.add_widget(self.hud_label)

        self.over_label = Label(
            text="",
            font_size="25sp",
            bold=True,
            halign="center",
            pos=(Window.width / 2 - 120, Window.height / 2),
        )
        self.add_widget(self.over_label)

        for _ in range(5):
            self.enemies.append(self.create_enemy())

        Clock.schedule_interval(self.update, 1.0 / 60.0)

    def _keyboard_closed(self):
        if self._keyboard:
            self._keyboard.unbind(on_key_down=self._on_key_down)
            self._keyboard.unbind(on_key_up=self._on_key_up)
            self._keyboard = None

    def _on_key_down(self, keyboard, keycode, text, modifiers):
        key = keycode[1]
        self.keys_pressed.add(key)
        if self.game_over and key in ("spacebar", "enter", "r"):
            self.restart_game()
        return True

    def _on_key_up(self, keyboard, keycode):
        key = keycode[1]
        if key in self.keys_pressed:
            self.keys_pressed.remove(key)
        return True

    def setup_sounds(self):
        try:
            tmp_dir = tempfile.gettempdir()
            laser_path = f"{tmp_dir}/laser.wav"
            boom_path = f"{tmp_dir}/boom.wav"
            power_path = f"{tmp_dir}/power.wav"

            generate_tone(laser_path, 900, 250, 0.08, 0.15)
            generate_tone(boom_path, 160, 40, 0.22, 0.35)
            generate_tone(power_path, 400, 1100, 0.25, 0.25)

            self.snd_laser = SoundLoader.load(laser_path)
            self.snd_boom = SoundLoader.load(boom_path)
            self.snd_power = SoundLoader.load(power_path)
        except Exception:
            self.snd_laser = self.snd_boom = self.snd_power = None

    def play_snd(self, snd):
        if snd:
            snd.stop()
            snd.play()

    def create_enemy(self):
        is_yellow = random.random() >= 0.7
        return {
            "x": random.randint(40, max(50, int(Window.width - 40))),
            "y": Window.height + random.randint(30, 350),
            "radius": 20,
            "color": (1, 0.85, 0, 1) if is_yellow else (1, 0.18, 0.3, 1),
            "points": 5 if is_yellow else 2,
            "speed_bonus": 1.4 if is_yellow else 0,
        }

    def spawn_boss(self):
        max_hp = 25 + (self.level * 5)
        self.boss = {
            "x": Window.width / 2,
            "y": Window.height - 130,
            "width": 120,
            "height": 70,
            "hp": max_hp,
            "max_hp": max_hp,
            "dir": 3.5,
        }

    def spawn_explosion(self, x, y, color, count=14):
        for _ in range(count):
            angle = random.uniform(0, 2 * math.pi)
            speed = random.uniform(2, 7)
            self.particles.append({
                "x": x,
                "y": y,
                "vx": math.cos(angle) * speed,
                "vy": math.sin(angle) * speed,
                "life": 1.0,
                "color": color,
            })

    def maybe_spawn_powerup(self, x, y):
        if random.random() < 0.18:
            ptype = random.choice(["triple", "shield", "life"])
            colors = {
                "triple": (0.7, 0.2, 1, 1),
                "shield": (0.1, 0.7, 1, 1),
                "life": (0.2, 1, 0.3, 1),
            }
            self.powerups.append({
                "x": x,
                "y": y,
                "type": ptype,
                "color": colors[ptype],
                "radius": 16,
            })

    def on_touch_down(self, touch):
        if self.game_over:
            self.restart_game()
            return True
        self.touch_active = True
        self.player_x = max(
            self.player_size, min(Window.width - self.player_size, touch.x)
        )
        return True

    def on_touch_move(self, touch):
        if not self.game_over:
            self.player_x = max(
                self.player_size, min(Window.width - self.player_size, touch.x)
            )
        return True

    def on_touch_up(self, touch):
        self.touch_active = False
        return True

    def restart_game(self):
        self.score = 0
        self.level = 1
        self.lives = 3
        self.base_enemy_speed = 3.0
        self.triple_shot_timer = 0
        self.shield_timer = 0
        self.boss = None
        self.last_boss_level = 0
        self.game_over = False
        self.bullets.clear()
        self.particles.clear()
        self.powerups.clear()
        self.enemies = [self.create_enemy() for _ in range(5)]
        self.over_label.text = ""
        self.update_hud()

    def update_hud(self):
        hearts = "♥" * self.lives
        self.hud_label.text = (
            f"Score: {self.score}  |  Lvl: {self.level}  |  {hearts}"
        )

    def damage_player(self):
        if self.shield_timer > 0:
            return
        self.lives -= 1
        self.play_snd(self.snd_boom)
        self.spawn_explosion(self.player_x, self.player_y, (0, 1, 1, 1), 20)
        self.update_hud()
        if self.lives <= 0:
            self.game_over = True
            self.over_label.text = f"GAME OVER!\nScore: {self.score}  |  Level: {self.level}\nTap or Press Space to Restart"

    def update(self, dt):
        self.hud_label.pos = (Window.width / 2 - 140, Window.height - 65)
        self.over_label.pos = (Window.width / 2 - 120, Window.height / 2)

        for s in self.stars:
            s["y"] -= s["speed"]
            if s["y"] < 0:
                s["y"] = Window.height
                s["x"] = random.randint(0, max(100, int(Window.width)))

        if self.game_over:
            self.draw_elements()
            return

        # حركة الكيبورد (الأسهم)
        if "left" in self.keys_pressed or "a" in self.keys_pressed:
            self.player_x = max(self.player_size, self.player_x - 8)
        if "right" in self.keys_pressed or "d" in self.keys_pressed:
            self.player_x = min(
                Window.width - self.player_size, self.player_x + 8
            )

        if self.triple_shot_timer > 0:
            self.triple_shot_timer -= dt
        if self.shield_timer > 0:
            self.shield_timer -= dt

        # الضرب باللمس أو الماوس أو المسافة/السهم العلوي
        is_firing = (
            self.touch_active
            or ("spacebar" in self.keys_pressed)
            or ("up" in self.keys_pressed)
        )
        self.shot_timer += dt
        if is_firing and self.shot_timer >= 0.14:
            self.play_snd(self.snd_laser)
            if self.triple_shot_timer > 0:
                self.bullets.append(
                    {"x": self.player_x, "y": self.player_y + 35, "vx": 0}
                )
                self.bullets.append({
                    "x": self.player_x - 15,
                    "y": self.player_y + 25,
                    "vx": -2.5,
                })
                self.bullets.append(
                    {"x": self.player_x + 15, "y": self.player_y + 25, "vx": 2.5}
                )
            else:
                self.bullets.append(
                    {"x": self.player_x, "y": self.player_y + 35, "vx": 0}
                )
            self.shot_timer = 0

        for b in self.bullets[:]:
            b["y"] += 15
            b["x"] += b["vx"]
            if b["y"] > Window.height or b["x"] < 0 or b["x"] > Window.width:
                self.bullets.remove(b)

        for p in self.powerups[:]:
            p["y"] -= 3.5
            dist = math.hypot(self.player_x - p["x"], self.player_y - p["y"])
            if dist < self.player_size + p["radius"]:
                self.play_snd(self.snd_power)
                if p["type"] == "triple":
                    self.triple_shot_timer = 8.0
                elif p["type"] == "shield":
                    self.shield_timer = 8.0
                elif p["type"] == "life" and self.lives < 5:
                    self.lives += 1
                    self.update_hud()
                self.powerups.remove(p)
            elif p["y"] < 0:
                self.powerups.remove(p)

        for pt in self.particles[:]:
            pt["x"] += pt["vx"]
            pt["y"] += pt["vy"]
            pt["life"] -= 0.04
            if pt["life"] <= 0:
                self.particles.remove(pt)

        if (
            self.level % 5 == 0
            and self.boss is None
            and self.last_boss_level != self.level
        ):
            self.spawn_boss()
            self.last_boss_level = self.level

        if self.boss:
            self.boss["x"] += self.boss["dir"]
            if (
                self.boss["x"] - self.boss["width"] / 2 < 10
                or self.boss["x"] + self.boss["width"] / 2 > Window.width - 10
            ):
                self.boss["dir"] *= -1

            for b in self.bullets[:]:
                if (
                    abs(b["x"] - self.boss["x"]) < self.boss["width"] / 2
                    and abs(b["y"] - self.boss["y"]) < self.boss["height"] / 2
                ):
                    self.bullets.remove(b)
                    self.boss["hp"] -= 1
                    self.spawn_explosion(b["x"], b["y"], (1, 0.5, 0, 1), 5)
                    if self.boss["hp"] <= 0:
                        self.play_snd(self.snd_boom)
                        self.spawn_explosion(
                            self.boss["x"], self.boss["y"], (1, 0.2, 0.2, 1), 35
                        )
                        self.score += 50
                        self.boss = None
                        self.check_level_up()
                        break

        for enemy in self.enemies:
            enemy["y"] -= self.base_enemy_speed + enemy["speed_bonus"]

            for b in self.bullets[:]:
                dist = math.hypot(b["x"] - enemy["x"], b["y"] - enemy["y"])
                if dist < enemy["radius"] + 12:
                    self.bullets.remove(b)
                    self.play_snd(self.snd_boom)
                    self.spawn_explosion(enemy["x"], enemy["y"], enemy["color"])
                    self.maybe_spawn_powerup(enemy["x"], enemy["y"])
                    self.score += enemy["points"]
                    self.check_level_up()
                    enemy.update(self.create_enemy())
                    break

            p_dist = math.hypot(
                self.player_x - enemy["x"], self.player_y - enemy["y"]
            )
            if p_dist < enemy["radius"] + self.player_size - 8:
                enemy.update(self.create_enemy())
                self.damage_player()
            elif enemy["y"] < 0:
                enemy.update(self.create_enemy())
                self.damage_player()

        self.draw_elements()

    def check_level_up(self):
        new_lvl = (self.score // 20) + 1
        if new_lvl > self.level:
            self.level = new_lvl
            self.base_enemy_speed += 0.5
        self.update_hud()

    def draw_elements(self):
        self.canvas.before.clear()
        with self.canvas.before:
            Color(0.03, 0.03, 0.07, 1)
            Rectangle(pos=(0, 0), size=(Window.width, Window.height))

            Color(0.8, 0.85, 1, 0.7)
            for s in self.stars:
                Rectangle(pos=(s["x"], s["y"]), size=(s["size"], s["size"]))

            if self.shield_timer > 0:
                Color(0.1, 0.7, 1, 0.35)
                Ellipse(
                    pos=(self.player_x - 45, self.player_y - 45), size=(90, 90)
                )

            Color(0, 1, 1, 1)
            Triangle(
                points=[
                    self.player_x,
                    self.player_y + self.player_size,
                    self.player_x - self.player_size,
                    self.player_y - self.player_size,
                    self.player_x + self.player_size,
                    self.player_y - self.player_size,
                ]
            )

            Color(0.2, 1, 0.1, 1)
            for b in self.bullets:
                Rectangle(pos=(b["x"] - 3, b["y"]), size=(6, 18))

            for p in self.powerups:
                Color(*p["color"])
                r = p["radius"]
                Ellipse(pos=(p["x"] - r, p["y"] - r), size=(r * 2, r * 2))

            if self.boss:
                bx, by = self.boss["x"], self.boss["y"]
                bw, bh = self.boss["width"], self.boss["height"]
                Color(0.9, 0.1, 0.2, 1)
                Rectangle(pos=(bx - bw / 2, by - bh / 2), size=(bw, bh))
                hp_ratio = max(0, self.boss["hp"] / self.boss["max_hp"])
                Color(0.2, 1, 0.2, 1)
                Rectangle(
                    pos=(bx - bw / 2, by + bh / 2 + 8),
                    size=(bw * hp_ratio, 8),
                )

            for enemy in self.enemies:
                Color(*enemy["color"])
                r = enemy["radius"]
                Ellipse(
                    pos=(enemy["x"] - r, enemy["y"] - r), size=(r * 2, r * 2)
                )

            for pt in self.particles:
                c = pt["color"]
                Color(c[0], c[1], c[2], max(0, pt["life"]))
                Rectangle(pos=(pt["x"], pt["y"]), size=(5, 5))


class SpaceShooterProApp(App):

    def build(self):
        return SpaceGamePro()


if __name__ == "__main__":
    SpaceShooterProApp().run()