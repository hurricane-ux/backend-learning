from raylib import *
from raylib import ffi
import math
import requests

# raylib 6.x 的字符串参数要求 bytes（InitWindow/DrawText/MeasureText 的 title/text 都是 bytes）
# 这里包一层：自动把 str 转成 bytes，让下面代码照常用字符串
_InitWindow = InitWindow
_DrawText = DrawText
_MeasureText = MeasureText


def InitWindow(width, height, title):
    _InitWindow(width, height, title.encode() if isinstance(title, str) else title)


def DrawText(text, x, y, size, color):
    _DrawText(text.encode() if isinstance(text, str) else text, x, y, size, color)


def MeasureText(text, size):
    return _MeasureText(text.encode() if isinstance(text, str) else text, size)


# raylib 6.x 的结构体通过 cffi 构造，这里还原成 Color(...) / Rectangle(...) 的写法
def Color(r, g, b, a):
    return ffi.new("Color *", (r, g, b, a))[0]


def Rectangle(x, y, w, h):
    return ffi.new("Rectangle *", (x, y, w, h))[0]


# 鱼的种类数据（照搬 FISH_TYPES）
FISH_TYPES = [
    {"name": "Carp",    "color": ORANGE, "length": 60, "spring": 0.020, "damping": 0.90, "timerMin": 60,  "timerMax": 120, "behavior": "calm",    "difficulty": 1},
    {"name": "Catfish", "color": BROWN,  "length": 70, "spring": 0.015, "damping": 0.95, "timerMin": 90,  "timerMax": 200, "behavior": "calm",    "difficulty": 2},
    {"name": "Bass",    "color": RED,  "length": 50, "spring": 0.045, "damping": 0.93, "timerMin": 20,  "timerMax": 50,  "behavior": "darter",  "difficulty": 3},
    {"name": "Eel",     "color": PURPLE, "length": 80, "spring": 0.030, "damping": 0.85, "timerMin": 20,  "timerMax": 40,  "behavior": "erratic", "difficulty": 4},
    {"name": "Legend",  "color": GOLD,   "length": 90, "spring": 0.060, "damping": 0.95, "timerMin": 15,  "timerMax": 35,  "behavior": "darter",  "difficulty": 5},
]

BEHAVIOR_NAMES = {
    "calm":    "Calm",
    "darter":  "Darter",
    "erratic": "Erratic",
    "sinker":  "Sinker",
}
name = "jack"


class FishGame:
    def __init__(self):
        self.screen_width = 1600
        self.screen_height = 1200
        self.state = "TITLE"

        # 钓鱼条
        self.fishline_x = 600
        self.fishline_y = 200
        self.fishline_width = 100
        self.fishline_length = 700

        # 滑块
        self.green_y = self.fishline_y + self.fishline_length - 200
        self.green_length = 240
        self.greenspeed = 0.0

        # 鱼
        self.fish_y = self.fishline_y + self.fishline_length - 200
        self.fishspeed = 0.0
        self.targetfish = 400
        self.fish_timer = 0
        self.current_type = 0

        self.game_over = False
        self.caught = False
        self.score = 0
        self.win = False
        self.progressline = 0.5

    def run(self):
        InitWindow(self.screen_width, self.screen_height, "Fish Going")
        SetTargetFPS(60)
        SetExitKey(0)
        while not WindowShouldClose():
            self.update()
            self.draw()
        CloseWindow()

    def update(self):
        clicked = IsMouseButtonPressed(MOUSE_BUTTON_LEFT)
        esc = IsKeyPressed(KEY_ESCAPE)
        mouse = GetMousePosition()

        if self.state == "TITLE":
            if clicked:
                self.state = "SELECT"

        elif self.state == "SELECT":
            if esc:
                self.state = "TITLE"
                return
            for i in range(len(FISH_TYPES)):
                card = Rectangle(
                    (self.screen_width - 600) / 2.0,
                    220.0 + i * 130, 600, 110)
                if CheckCollisionPointRec(mouse, card) and clicked:
                    self.current_type = i
                    self.green_y = self.fishline_y + self.fishline_length - 200
                    self.greenspeed = 0.0
                    self.fish_y = self.fishline_y + self.fishline_length - 200
                    self.fishspeed = 0.0
                    self.targetfish = 400
                    self.fish_timer = 0
                    self.progressline = 0.5
                    self.game_over = False
                    self.caught = False
                    self.score = 0
                    self.state = "PLAYING"
                    break

        elif self.state == "PLAYING":
            if esc:
                self.state = "TITLE"
                return
            if self.game_over:
                self.state = "GAMEOVER"
                return

            fish = FISH_TYPES[self.current_type]
            holding = IsMouseButtonDown(MOUSE_BUTTON_LEFT)
            tapped = IsMouseButtonPressed(MOUSE_BUTTON_LEFT)

            # 滑块物理
            if holding:
                self.greenspeed -= 0.6
            else:
                self.greenspeed += 0.3
            if self.greenspeed > 7.0:
                self.greenspeed = 7.0
            if self.greenspeed < -7.0:
                self.greenspeed = -7.0
            self.green_y += self.greenspeed

            top = self.fishline_y
            bottom = self.fishline_y + self.fishline_length
            if self.green_y <= top:
                self.green_y = top
                self.greenspeed = -self.greenspeed * 0.8

            near_dist = 35.0
            if (self.green_y + self.green_length >= bottom - near_dist
                    and self.greenspeed > 0 and tapped):
                self.green_y = bottom - self.green_length
                self.greenspeed = 0.0
            if self.green_y >= bottom - self.green_length:
                self.green_y = bottom - self.green_length
                self.greenspeed = -self.greenspeed * 0.8

            # 进度
            self.win = (self.fish_y < self.green_y + self.green_length
                        and self.green_y < self.fish_y + fish["length"])
            self.progressline += 0.002 if self.win else -0.003
            if self.progressline > 1:
                self.progressline = 1
                self.game_over = True
                self.caught = True
                self.score =  fish["difficulty"]*fish["length"]
                try:
                   requests.post("http://127.0.0.1:8000/score",
                   json={"name": name, "score": self.score},
                   timeout= 2,
                 )
                except requests.RequestException as e:
                    print("提交分数:",e)   


                self.state = "GAMEOVER"
                return
            if self.progressline < 0:
                self.progressline = 0
                self.game_over = True
                self.caught = False
                self.state = "GAMEOVER"
                return

            # 鱼游动——按行为分流
            b = fish["behavior"]
            if b == "calm":
                self.fish_timer -= 1
                if self.fish_timer <= 0:
                    self.targetfish = self.fishline_y + GetRandomValue(
                        0, self.fishline_length - fish["length"])
                    self.fish_timer = GetRandomValue(
                        fish["timerMin"], fish["timerMax"])
                bounce = self.targetfish - self.fish_y
                self.fishspeed += bounce * fish["spring"]
                self.fishspeed *= fish["damping"]
                self.fish_y += self.fishspeed

            elif b == "darter":
                self.fish_timer -= 1
                if self.fish_timer <= 0:
                    self.targetfish = self.fishline_y + GetRandomValue(
                        0, self.fishline_length - fish["length"])
                    self.fish_timer = GetRandomValue(
                        fish["timerMin"], fish["timerMax"])
                    bounce = self.targetfish - self.fish_y
                    self.fishspeed = bounce * 0.15
                self.fishspeed *= 0.92
                self.fish_y += self.fishspeed

            elif b == "erratic":
                self.fish_timer -= 1
                if self.fish_timer <= 0:
                    self.targetfish = self.fishline_y + GetRandomValue(
                        0, self.fishline_length - fish["length"])
                    self.fish_timer = GetRandomValue(
                        fish["timerMin"], fish["timerMax"])
                bounce = self.targetfish - self.fish_y
                self.fishspeed += bounce * fish["spring"]
                self.fishspeed *= fish["damping"]
                self.fishspeed += float(GetRandomValue(-3, 3))
                self.fish_y += self.fishspeed

            elif b == "sinker":
                self.fish_timer -= 1
                if self.fish_timer <= 0:
                    self.targetfish = self.fishline_y + self.fishline_length \
                        - fish["length"] - GetRandomValue(0, 200)
                    self.fish_timer = GetRandomValue(
                        fish["timerMin"], fish["timerMax"])
                bounce = self.targetfish - self.fish_y
                self.fishspeed += bounce * fish["spring"]
                self.fishspeed *= fish["damping"]
                self.fish_y += self.fishspeed
                self.fish_y += 1.5

            # 边界
            if self.fish_y < self.fishline_y:
                self.fish_y = self.fishline_y
                self.fishspeed = 0
            if self.fish_y + fish["length"] > self.fishline_y + self.fishline_length:
                self.fish_y = self.fishline_y + self.fishline_length - fish["length"]
                self.fishspeed = 0

        elif self.state == "GAMEOVER":
            if clicked or esc:
                self.state = "TITLE"

    def draw(self):
        BeginDrawing()

        if self.state == "TITLE":
            t = GetTime()
            ClearBackground(ColorFromHSV(200, 0.55, 0.5))

            deco_x = 200 + int(400 * (0.5 + 0.5 * math.sin(t * 0.6)))
            deco_y = 420 + int(25 * math.sin(t * 1.8))
            DrawRectangle(deco_x, deco_y, 60, 30, ORANGE)

            title_y = 280 + int(12 * math.sin(t * 2.0))
            tw = MeasureText("Fish Going", 120)
            DrawText("Fish Going", self.screen_width // 2 - tw // 2,
                      title_y, 120, YELLOW)

            alpha = int(180 + 75 * math.sin(t * 3.0))
            pw = MeasureText("Click to Start", 48)
            DrawText("Click to Start", self.screen_width // 2 - pw // 2,
                      600, 48, Color(255, 255, 255, alpha))

            ew = MeasureText("Press ESC to quit", 24)
            DrawText("Press ESC to quit", self.screen_width // 2 - ew // 2,
                      900, 24, LIGHTGRAY)

        elif self.state == "SELECT":
            ClearBackground(ColorFromHSV(200, 0.5, 0.4))

            tw = MeasureText("Choose Your Fish", 80)
            DrawText("Choose Your Fish", self.screen_width // 2 - tw // 2,
                      100, 80, YELLOW)

            hw = MeasureText("Click a fish to start   |   ESC to go back", 28)
            DrawText("Click a fish to start   |   ESC to go back",
                      self.screen_width // 2 - hw // 2, 180, 28, LIGHTGRAY)

            mouse = GetMousePosition()
            for i in range(len(FISH_TYPES)):
                card = Rectangle(
                    (self.screen_width - 600) / 2.0,
                    220.0 + i * 130, 600, 110)
                hover = CheckCollisionPointRec(mouse, card)

                DrawRectangleRec(card, Fade(WHITE, 0.25) if hover
                                   else Fade(WHITE, 0.10))
                DrawRectangleLinesEx(card, 2, YELLOW if hover
                                        else Fade(WHITE, 0.3))

                DrawRectangle(int(card.x) + 20, int(card.y) + 25, 60, 60,
                               FISH_TYPES[i]["color"])

                DrawText(FISH_TYPES[i]["name"], int(card.x) + 110,
                          int(card.y) + 20, 40, WHITE)

                dlw = MeasureText("Difficulty:", 24)
                DrawText("Difficulty:", int(card.x) + 110, int(card.y) + 70,
                          24, LIGHTGRAY)
                star_x = int(card.x) + 110 + dlw + 10
                for s in range(5):
                    sc = YELLOW if s < FISH_TYPES[i]["difficulty"] \
                        else Fade(GRAY, 0.3)
                    DrawText("*", star_x + s * 22, int(card.y) + 70, 28, sc)

                bn = BEHAVIOR_NAMES[FISH_TYPES[i]["behavior"]]
                bnw = MeasureText(bn, 24)
                DrawText(bn, int(card.x) + int(card.width) - bnw - 20,
                          int(card.y) + 20, 24, Fade(WHITE, 0.7))

                li = "Length: " + str(FISH_TYPES[i]["length"])
                lw = MeasureText(li, 24)
                DrawText(li, int(card.x) + int(card.width) - lw - 20,
                          int(card.y) + 75, 24, Fade(WHITE, 0.5))

        elif self.state == "PLAYING":
            fish = FISH_TYPES[self.current_type]
            ClearBackground(ColorFromHSV(210, 0.45, 0.30))

            DrawRectangle(self.fishline_x, self.fishline_y,
                           self.fishline_width, self.fishline_length,
                           Fade(BLUE, 0.4))
            DrawRectangle(self.fishline_x, int(self.green_y),
                           self.fishline_width, int(self.green_length), GREEN)
            DrawRectangle(self.fishline_x + 15, int(self.fish_y),
                           self.fishline_width - 30, fish["length"],
                           fish["color"])

            bar_x = self.fishline_x + self.fishline_width + 40
            DrawRectangleLines(bar_x, self.fishline_y, 24,
                                 self.fishline_length, DARKGRAY)
            ph = int(self.progressline * self.fishline_length)
            DrawRectangle(bar_x,
                           self.fishline_y + self.fishline_length - ph,
                           24, ph, GREEN if self.win else RED)

            DrawText(fish["name"], 50, 50, 36, WHITE)
            DrawText("(ESC to quit)", 50, 100, 24, LIGHTGRAY)

        else:  # GAMEOVER
            fish = FISH_TYPES[self.current_type]
            ClearBackground(ColorFromHSV(210, 0.45, 0.30))

            DrawRectangle(self.fishline_x, self.fishline_y,
                           self.fishline_width, self.fishline_length,
                           Fade(BLUE, 0.4))
            DrawRectangle(self.fishline_x, int(self.green_y),
                           self.fishline_width, int(self.green_length), GREEN)
            DrawRectangle(self.fishline_x + 15, int(self.fish_y),
                           self.fishline_width - 30, fish["length"],
                           fish["color"])

            bar_x = self.fishline_x + self.fishline_width + 40
            DrawRectangleLines(bar_x, self.fishline_y, 24,
                                 self.fishline_length, DARKGRAY)
            ph = int(self.progressline * self.fishline_length)
            DrawRectangle(bar_x,
                           self.fishline_y + self.fishline_length - ph,
                           24, ph, GREEN if self.caught else RED)

            msg = "Catch!" if self.caught else "Fish escaped..."
            tw = MeasureText(msg, 80)
            DrawText(msg, self.screen_width // 2 - tw // 2,
                      self.screen_height // 2 - 100, 80,
                      GREEN if self.caught else RED)

            nw = MeasureText(fish["name"], 36)
            DrawText(fish["name"], self.screen_width // 2 - nw // 2,
                      self.screen_height // 2 - 20, 36, Fade(WHITE, 0.7))

            sw = MeasureText("Score: " + str(self.score), 36)
            DrawText("Score: " + str(self.score),
                      self.screen_width // 2 - sw // 2,
                      self.screen_height // 2 + 20, 36, YELLOW)

            t = GetTime()
            alpha = int(180 + 75 * math.sin(t * 3.0))
            pw = MeasureText("Click to continue", 36)
            DrawText("Click to continue", self.screen_width // 2 - pw // 2,
                      self.screen_height // 2 + 60, 36,
                      Color(255, 255, 255, alpha))

        EndDrawing()


if __name__ == "__main__":
    FishGame().run()
