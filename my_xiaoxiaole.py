# -*- coding: utf-8 -*-
"""
LUCKY SPRING - 消消乐
第一步：纯 UI（8x8 网格、酒红背景、舞台底板、7 色占位方块、本地图片接口已预留）
第二步：点击交互（选中高亮、相邻交换）
第三步：核心消除（三连以上消除计分、平滑下落补位、无效交换弹回、震屏 + 鼓励语）
"""
import os
import sys
import random
import pygame

# ==================== 配置区 ====================
GRID_SIZE = 8            # 棋盘 8x8
CELL = 64                # 每格尺寸
GRID_PIXEL = GRID_SIZE * CELL
MARGIN = 46              # 窗口四周留白
TITLE_H = 96             # 顶部标题区高度
WIN_W = GRID_PIXEL + MARGIN * 2
WIN_H = GRID_PIXEL + MARGIN * 2 + TITLE_H
FPS = 60

# ---- 动画参数 ----
SWAP_DUR   = 0.16    # 交换动画时长（秒）
CLEAR_DUR  = 0.22    # 消除动画时长（秒）
FALL_SPEED = 520.0   # 下落速度（像素/秒），保证逐格平滑可见
SHAKE_DUR  = 0.25    # 震屏时长（秒）
SHAKE_AMP  = 7       # 震屏幅度（像素）
TEXT_DUR   = 1.1     # 鼓励语显示时长（秒）

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ASSET_DIR = os.path.join(BASE_DIR, "images")

# ---- 配色 ----
WINE_RED      = (96, 20, 38)    # 全屏酒红背景
WINE_DARK     = (66, 12, 26)    # 背景暗角
WINE_LIGHT    = (118, 28, 48)   # 背景亮斑
STAGE_FRAME   = (58, 14, 26)    # 舞台外框（深木色）
STAGE_PANEL   = (126, 40, 60)   # 舞台面板
STAGE_SLOT_A  = (106, 30, 50)   # 格子底色 A
STAGE_SLOT_B  = (114, 34, 54)   # 格子底色 B（交替产生纹理）
GOLD          = (232, 190, 100) # 标题金色
GEM_BORDER    = (30, 10, 18)    # 占位方块描边
GRID_LINE     = (232, 190, 100, 60)  # 网格线：浅金、半透明（不喧宾夺主）

# 7 种占位方块颜色（红橙黄绿青蓝紫）
GEM_COLORS = [
    (214, 66, 62),    # 红
    (238, 138, 52),   # 橙
    (242, 208, 74),   # 黄
    (92, 186, 96),    # 绿
    (72, 188, 196),   # 青
    (84, 122, 216),   # 蓝
    (172, 92, 198),   # 紫
]

# 鼓励语分档：消除数量 -> (文字, 颜色)
PRAISE_TIERS = [
    (5, ("AMAZING!", (255, 215, 90))),
    (4, ("GREAT!",   (255, 165, 80))),
    (3, ("NICE!",    (255, 255, 255))),
]


# ==================== 资源接口 ====================
def load_gem_images():
    """
    本地图片读取接口（已预留）。
    约定：把 7 张素材放到脚本同目录的 images/ 下，命名为 gem1.png ~ gem7.png，
    尺寸任意（会自动缩放到 CELL x CELL），带透明通道效果最佳。
    若某张图缺失，则该格继续使用纯色占位方块。
    """
    images = []
    for i in range(1, 8):
        path = os.path.join(ASSET_DIR, "gem%d.png" % i)
        if os.path.isfile(path):
            try:
                img = pygame.image.load(path).convert_alpha()
                img = pygame.transform.smoothscale(img, (CELL, CELL))
                images.append(img)
            except pygame.error:
                images.append(None)
        else:
            images.append(None)
    return images


# ==================== 背景绘制 ====================
def draw_background(surf):
    """全屏酒红背景 + 暗角 + 装饰光斑，避免画面单调。"""
    surf.fill(WINE_RED)
    w, h = surf.get_size()
    vign = pygame.Surface((w, h), pygame.SRCALPHA)
    steps = 26
    for i in range(steps):
        alpha = int(120 * (1 - i / steps))
        rect = pygame.Rect(i * 6, i * 6, w - i * 12, h - i * 12)
        pygame.draw.rect(vign, (WINE_DARK[0], WINE_DARK[1], WINE_DARK[2], alpha // 3),
                         rect, width=6, border_radius=18)
    surf.blit(vign, (0, 0))
    rng = random.Random(20260101)
    for _ in range(9):
        cx, cy = rng.randint(0, w), rng.randint(0, h)
        r = rng.randint(40, 110)
        spot = pygame.Surface((r * 2, r * 2), pygame.SRCALPHA)
        pygame.draw.circle(spot, (WINE_LIGHT[0], WINE_LIGHT[1], WINE_LIGHT[2], 22), (r, r), r)
        surf.blit(spot, (cx - r, cy - r))


def draw_title(surf, font):
    text = font.render("L U C K Y   S P R I N G", True, GOLD)
    shadow = font.render("L U C K Y   S P R I N G", True, (40, 8, 16))
    tx = (surf.get_width() - text.get_width()) // 2
    ty = 26
    surf.blit(shadow, (tx + 2, ty + 3))
    surf.blit(text, (tx, ty))


def draw_score(surf, font, score):
    text = font.render("SCORE  %d" % score, True, GOLD)
    shadow = font.render("SCORE  %d" % score, True, (40, 8, 16))
    x = surf.get_width() - text.get_width() - MARGIN
    y = 34
    surf.blit(shadow, (x + 2, y + 3))
    surf.blit(text, (x, y))


# ==================== 舞台底板 ====================
def draw_stage(surf, board_rect):
    """棋盘下面的一层舞台/底板：外阴影 + 深色木框 + 内面板 + 金线，充实画面。"""
    pad = 26
    outer = board_rect.inflate(pad * 2, pad * 2)
    shadow = pygame.Surface(outer.size, pygame.SRCALPHA)
    pygame.draw.rect(shadow, (0, 0, 0, 90), shadow.get_rect(), border_radius=30)
    surf.blit(shadow, (outer.x + 8, outer.y + 10))
    pygame.draw.rect(surf, STAGE_FRAME, outer, border_radius=26)
    pygame.draw.rect(surf, (86, 24, 40), outer, width=3, border_radius=26)
    inner = outer.inflate(-20, -20)
    pygame.draw.rect(surf, STAGE_PANEL, inner, border_radius=20)
    half = inner.copy()
    half.height //= 2
    half.y += half.height
    darker = pygame.Surface(half.size, pygame.SRCALPHA)
    pygame.draw.rect(darker, (0, 0, 0, 40), darker.get_rect(), border_radius=16)
    surf.blit(darker, half.topleft)
    gold_line = outer.inflate(-12, -12)
    pygame.draw.rect(surf, (200, 160, 90), gold_line, width=2, border_radius=22)
    for corner in (gold_line.topleft, gold_line.topright,
                   gold_line.bottomleft, gold_line.bottomright):
        pygame.draw.circle(surf, GOLD, corner, 5)
        pygame.draw.circle(surf, STAGE_FRAME, corner, 2)


# ==================== 棋盘 ====================
class Board:
    def __init__(self, gem_images):
        self.gem_images = gem_images  # 长度 7 的列表，None 表示该类仍用纯色占位
        self.selected = None          # 当前选中的格子 (r, c)，None 表示未选中
        # 随机铺满 8x8 占位方块（保证无现成三连且至少存在一步可行交换）
        self._random_fill_valid()
        # ---- 消除/动画状态机 ----
        # idle: 待输入; swapping: 交换中; swap_back: 无效交换弹回;
        # clearing: 消除动画; falling: 下落补位
        self.state = "idle"
        self.anim = None
        self.score = 0
        self.combo = 0            # 连锁倍数（一次交换引发的连续消除轮数）
        self.shake_t = 0.0        # 震屏剩余时间
        self.float_text = None    # {"text", "color", "t", "dur"}
        self.pending_deadlock = None  # 强制死局后的短暂停留计时（测试用）
        self.click_sound = None   # 消除音效（Sound 对象），由 main 注入
        try:
            self.big_font = pygame.font.SysFont("arialblack,dejavusans,sansserif", 60, bold=True)
        except Exception:
            self.big_font = pygame.font.Font(None, 72)

    def cell_rect(self, r, c, board_rect):
        return pygame.Rect(board_rect.x + c * CELL, board_rect.y + r * CELL, CELL, CELL)

    # ---------- 消除检测 ----------
    def find_matches(self):
        """扫描横/竖方向，返回长度 >= 3 的同色连通集合 {(r, c)}。"""
        matches = set()
        for r in range(GRID_SIZE):
            run = 1
            for c in range(1, GRID_SIZE + 1):
                if c < GRID_SIZE and self.grid[r][c] == self.grid[r][c - 1]:
                    run += 1
                else:
                    if run >= 3:
                        matches.update((r, cc) for cc in range(c - run, c))
                    run = 1
        for c in range(GRID_SIZE):
            run = 1
            for r in range(1, GRID_SIZE + 1):
                if r < GRID_SIZE and self.grid[r][c] == self.grid[r - 1][c]:
                    run += 1
                else:
                    if run >= 3:
                        matches.update((rr, c) for rr in range(r - run, r))
                    run = 1
        return matches

    # ---------- 死局检测 ----------
    def has_possible_move(self):
        """遍历全盘所有相邻对，虚拟交换试探能否形成消除。"""
        for r in range(GRID_SIZE):
            for c in range(GRID_SIZE):
                for dr, dc in ((0, 1), (1, 0)):
                    r2, c2 = r + dr, c + dc
                    if r2 >= GRID_SIZE or c2 >= GRID_SIZE:
                        continue
                    # 虚拟交换 -> 试探 -> 换回
                    self.grid[r][c], self.grid[r2][c2] = self.grid[r2][c2], self.grid[r][c]
                    ok = bool(self.find_matches())
                    self.grid[r][c], self.grid[r2][c2] = self.grid[r2][c2], self.grid[r][c]
                    if ok:
                        return True
        return False

    def _random_fill_valid(self):
        """随机铺满：保证无生成即三连，且至少存在一步可行交换。"""
        while True:
            grid = []
            for r in range(GRID_SIZE):
                row = []
                for c in range(GRID_SIZE):
                    while True:
                        v = random.randrange(len(GEM_COLORS))
                        if c >= 2 and row[c - 1] == v and row[c - 2] == v:
                            continue  # 避免横向生成即三连
                        if r >= 2 and grid[r - 1][c] == v and grid[r - 2][c] == v:
                            continue  # 避免纵向生成即三连
                        row.append(v)
                        break
                grid.append(row)
            self.grid = grid
            if self.has_possible_move():
                break

    def reshuffle(self):
        """洗牌重排（保留牌面种类，整体重新随机布局），并提示玩家。"""
        self._random_fill_valid()
        self.selected = None
        self.float_text = {"text": "SHUFFLE!", "color": GOLD, "t": 0.0, "dur": TEXT_DUR}

    def _check_deadlock(self):
        """回 idle 后调用：全盘无任何可行交换则自动洗牌。"""
        if self.state != "idle":
            return
        if not self.has_possible_move():
            self.reshuffle()

    def force_deadlock(self):
        """测试快捷键（D）：把全盘设为无解图案——任意相邻交换都无法形成三连。
        保留约 0.9 秒让玩家看到死局盘面，随后自动触发洗牌检测。"""
        for r in range(GRID_SIZE):
            for c in range(GRID_SIZE):
                self.grid[r][c] = (2 * r + c) % 4  # 行内步进1、列间步进2的周期图案
        self.selected = None
        self.state = "idle"
        self.anim = None
        self.pending_deadlock = 0.9

    # ---------- 点击交互 ----------
    def handle_click(self, pos, board_rect):
        """
        点击规则（仅 idle 状态响应，动画中忽略点击）：
          - 未选中时点击 -> 选中该方块
          - 点击已选中的方块 -> 取消选中
          - 点击与选中方块相邻的方块 -> 发起交换动画（有效则消除，无效则弹回）
          - 点击不相邻的方块 -> 改选新方块
          - 点击棋盘外 -> 取消选中
        """
        if self.state != "idle":
            return
        if not board_rect.collidepoint(pos):
            self.selected = None
            return
        c = (pos[0] - board_rect.x) // CELL
        r = (pos[1] - board_rect.y) // CELL
        if not (0 <= r < GRID_SIZE and 0 <= c < GRID_SIZE):
            self.selected = None
            return
        if self.selected is None:
            self.selected = (r, c)
            return
        sr, sc = self.selected
        if (sr, sc) == (r, c):
            self.selected = None
        elif abs(sr - r) + abs(sc - c) == 1:      # 相邻：发起交换动画
            self.selected = None
            self.state = "swapping"
            self.anim = {"cells": [(sr, sc), (r, c)], "t": 0.0}
        else:                                     # 不相邻：改选
            self.selected = (r, c)

    # ---------- 动画流转 ----------
    def _begin_clear(self, matches):
        """进入消除动画：计分（含连锁倍数）、分档鼓励语、震屏。"""
        cells = sorted(matches)
        n = len(cells)
        self.combo += 1
        self.score += n * 10 * self.combo
        for threshold, (text, color) in PRAISE_TIERS:
            if n >= threshold:
                break
        self.float_text = {"text": text, "color": color, "t": 0.0, "dur": TEXT_DUR}
        self.shake_t = SHAKE_DUR
        if self.click_sound is not None:
            self.click_sound.play()  # 消除音效
        self.anim = {"cells": cells, "t": 0.0}
        self.state = "clearing"

    def _finish_swap_anim(self):
        (r1, c1), (r2, c2) = self.anim["cells"]
        # 交换网格数据
        self.grid[r1][c1], self.grid[r2][c2] = self.grid[r2][c2], self.grid[r1][c1]
        if self.state == "swapping":
            matches = self.find_matches()
            if matches:
                self._begin_clear(matches)        # 有效交换 -> 消除
            else:
                self.state = "swap_back"          # 无效交换 -> 弹回动画
                self.anim = {"cells": [(r1, c1), (r2, c2)], "t": 0.0}
        else:  # swap_back 完成：换回原位，回到待输入
            self.state = "idle"
            self.anim = None
            self._check_deadlock()

    def _finish_clear(self):
        for (r, c) in self.anim["cells"]:
            self.grid[r][c] = None
        self.start_falling()

    def start_falling(self):
        """重力补位：现有方块下落，顶部补新方块（新块从棋盘上方落入）。"""
        moves = []
        for c in range(GRID_SIZE):
            write = GRID_SIZE - 1
            for r in range(GRID_SIZE - 1, -1, -1):
                if self.grid[r][c] is not None:
                    if write != r:
                        self.grid[write][c] = self.grid[r][c]
                        self.grid[r][c] = None
                        moves.append({"col": c, "from": r, "to": write,
                                      "v": self.grid[write][c], "t": 0.0})
                    write -= 1
            empties = write + 1  # 顶部空格数
            for i in range(write, -1, -1):
                v = random.randrange(len(GEM_COLORS))
                self.grid[i][c] = v
                moves.append({"col": c, "from": i - empties, "to": i, "v": v, "t": 0.0})
        self.anim = {"moves": moves}
        self.state = "falling"

    def _finish_fall(self):
        matches = self.find_matches()
        if matches:
            self._begin_clear(matches)  # 连锁消除
        else:
            self.state = "idle"
            self.anim = None
            self.combo = 0
            self._check_deadlock()

    def update(self, dt):
        """每帧推进动画状态机（dt 为秒）。"""
        if self.pending_deadlock is not None and self.state == "idle":
            self.pending_deadlock -= dt
            if self.pending_deadlock <= 0:
                self.pending_deadlock = None
                self._check_deadlock()  # 展示死局盘面片刻后自动洗牌
        if self.shake_t > 0:
            self.shake_t = max(0.0, self.shake_t - dt)
        if self.float_text:
            self.float_text["t"] += dt
            if self.float_text["t"] >= self.float_text["dur"]:
                self.float_text = None
        if self.state in ("swapping", "swap_back"):
            self.anim["t"] += dt / SWAP_DUR
            if self.anim["t"] >= 1.0:
                self._finish_swap_anim()
        elif self.state == "clearing":
            self.anim["t"] += dt / CLEAR_DUR
            if self.anim["t"] >= 1.0:
                self._finish_clear()
        elif self.state == "falling":
            done = True
            for mv in self.anim["moves"]:
                if mv["t"] < 1.0:
                    dist = abs(mv["to"] - mv["from"])
                    mv["t"] += dt * FALL_SPEED / (dist * CELL)
                    if mv["t"] < 1.0:
                        done = False
            if done:
                self._finish_fall()

    # ---------- 绘制 ----------
    def draw_gem_at(self, surf, v, x, y, scale=1.0, alpha=255):
        """在像素位置 (x, y) 绘制一个方块（支持缩放/透明度，供动画复用）。"""
        if v is None:
            return
        temp = pygame.Surface((CELL, CELL), pygame.SRCALPHA)
        inner = pygame.Rect(0, 0, CELL, CELL).inflate(-10, -10)
        size = max(2, int(inner.width * scale))
        img = self.gem_images[v] if v < len(self.gem_images) else None
        if img is not None:
            g = img if scale >= 1.0 else pygame.transform.smoothscale(img, (size, size))
            temp.blit(g, g.get_rect(center=(CELL // 2, CELL // 2)))
        else:
            rect = pygame.Rect(0, 0, size, size)
            rect.center = (CELL // 2, CELL // 2)
            pygame.draw.rect(temp, GEM_COLORS[v], rect,
                             border_radius=max(2, int(10 * scale)))
            pygame.draw.rect(temp, GEM_BORDER, rect, width=2,
                             border_radius=max(2, int(10 * scale)))
            hi = rect.inflate(-16, -12)
            pygame.draw.line(temp, (255, 255, 255), (hi.x + 6, hi.y), (hi.right - 6, hi.y), 2)
        if alpha < 255:
            temp.set_alpha(alpha)
        surf.blit(temp, (int(x), int(y)))

    def draw_slots(self, surf, board_rect):
        """棋盘格子底纹 + 半透明浅金网格线（1px，画在方块下层）。"""
        for r in range(GRID_SIZE):
            for c in range(GRID_SIZE):
                color = STAGE_SLOT_A if (r + c) % 2 == 0 else STAGE_SLOT_B
                pygame.draw.rect(surf, color, self.cell_rect(r, c, board_rect))
                top = self.cell_rect(r, c, board_rect)
                pygame.draw.line(surf, (140, 46, 68), top.topleft, top.topright, 2)
        lines = pygame.Surface((GRID_PIXEL, GRID_PIXEL), pygame.SRCALPHA)
        for i in range(GRID_SIZE + 1):
            p = min(i * CELL, GRID_PIXEL - 1)
            pygame.draw.line(lines, GRID_LINE, (p, 0), (p, GRID_PIXEL - 1), 1)
            pygame.draw.line(lines, GRID_LINE, (0, p), (GRID_PIXEL - 1, p), 1)
        surf.blit(lines, board_rect.topleft)

    def draw_gems(self, surf, board_rect):
        if self.state == "idle":
            # 静态路径：与已验证版本一致
            for r in range(GRID_SIZE):
                for c in range(GRID_SIZE):
                    rect = self.cell_rect(r, c, board_rect)
                    self.draw_gem_at(surf, self.grid[r][c], rect.x, rect.y)
            return
        # 动画路径：先算需要跳过的格子与额外绘制的移动方块
        skip = set()
        moving = []  # (v, x, y, scale, alpha)
        if self.state in ("swapping", "swap_back"):
            (r1, c1), (r2, c2) = self.anim["cells"]
            t = min(self.anim["t"], 1.0)
            skip = {(r1, c1), (r2, c2)}
            for (fr, fc), (tr, tc) in (((r1, c1), (r2, c2)), ((r2, c2), (r1, c1))):
                v = self.grid[fr][fc]
                x = board_rect.x + fc * CELL + (tc - fc) * CELL * t
                y = board_rect.y + fr * CELL + (tr - fr) * CELL * t
                moving.append((v, x, y, 1.0, 255))
        elif self.state == "clearing":
            t = min(self.anim["t"], 1.0)
            for (r, c) in self.anim["cells"]:
                skip.add((r, c))
                rect = self.cell_rect(r, c, board_rect)
                moving.append((self.grid[r][c], rect.x, rect.y, 1.0 - t, int(255 * (1 - t))))
        elif self.state == "falling":
            for mv in self.anim["moves"]:
                t = min(mv["t"], 1.0)
                skip.add((mv["to"], mv["col"]))
                x = board_rect.x + mv["col"] * CELL
                y = board_rect.y + mv["from"] * CELL + (mv["to"] - mv["from"]) * CELL * t
                moving.append((mv["v"], x, y, 1.0, 255))
        # 棋盘区域裁剪（新方块从棋盘上方落入，不能越界画到舞台外）
        surf.set_clip(board_rect)
        for r in range(GRID_SIZE):
            for c in range(GRID_SIZE):
                if (r, c) in skip or self.grid[r][c] is None:
                    continue
                rect = self.cell_rect(r, c, board_rect)
                self.draw_gem_at(surf, self.grid[r][c], rect.x, rect.y)
        for (v, x, y, scale, alpha) in moving:
            self.draw_gem_at(surf, v, x, y, scale, alpha)
        surf.set_clip(None)

    def draw_selection(self, surf, board_rect):
        """选中方块高亮：白色内框 + 半透明亮层 + 金色外框。"""
        if self.selected is None:
            return
        r, c = self.selected
        rect = self.cell_rect(r, c, board_rect).inflate(-6, -6)
        pygame.draw.rect(surf, (255, 255, 255), rect, width=3, border_radius=12)
        glow_surf = pygame.Surface(rect.size, pygame.SRCALPHA)
        pygame.draw.rect(glow_surf, (255, 255, 255, 45), glow_surf.get_rect(), border_radius=12)
        surf.blit(glow_surf, rect.topleft)
        pygame.draw.rect(surf, GOLD, rect.inflate(4, 4), width=2, border_radius=14)

    def draw_float_text(self, surf):
        """屏幕正中鼓励语：弹出 + 淡出，自动消失。"""
        ft = self.float_text
        if not ft:
            return
        t, dur = ft["t"], ft["dur"]
        base = self.big_font.render(ft["text"], True, ft["color"])
        shadow = self.big_font.render(ft["text"], True, (40, 8, 16))
        scale = 1.0
        if t < 0.12:
            scale = 0.5 + 0.5 * (t / 0.12)  # 弹出
        if scale < 1.0:
            w, h = base.get_size()
            base = pygame.transform.smoothscale(base, (max(1, int(w * scale)), max(1, int(h * scale))))
            shadow = pygame.transform.smoothscale(shadow, (max(1, int(w * scale)), max(1, int(h * scale))))
        card = pygame.Surface((base.get_width() + 6, base.get_height() + 8), pygame.SRCALPHA)
        card.blit(shadow, (5, 6))
        card.blit(base, (0, 0))
        alpha = 255
        if t > dur - 0.3:
            alpha = int(255 * max(0.0, (dur - t) / 0.3))  # 淡出
        card.set_alpha(alpha)
        surf.blit(card, card.get_rect(center=(surf.get_width() // 2, surf.get_height() // 2)))

    def draw(self, surf, board_rect):
        self.draw_slots(surf, board_rect)
        self.draw_gems(surf, board_rect)
        self.draw_selection(surf, board_rect)


# ==================== 主程序 ====================
def main():
    pygame.init()
    screen = pygame.display.set_mode((WIN_W, WIN_H))
    pygame.display.set_caption("LUCKY SPRING - 消消乐")
    clock = pygame.time.Clock()
    try:
        font = pygame.font.SysFont("arialblack,dejavusans,sansserif", 30, bold=True)
        score_font = pygame.font.SysFont("arialblack,dejavusans,sansserif", 22, bold=True)
    except Exception:
        font = pygame.font.Font(None, 36)
        score_font = pygame.font.Font(None, 28)

    gem_images = load_gem_images()   # 预留的本地图片接口，images/ 下有图会自动替换占位方块
    board = Board(gem_images)

    # ---- 音频：BGM 循环播放（音量 0.3）+ 消除音效 ----
    pygame.mixer.init()
    pygame.mixer.music.load(os.path.join(BASE_DIR, "bgm.ogg"))
    pygame.mixer.music.set_volume(0.3)
    pygame.mixer.music.play(-1)
    board.click_sound = pygame.mixer.Sound(os.path.join(BASE_DIR, "click.ogg"))

    board_rect = pygame.Rect(MARGIN, TITLE_H + MARGIN // 2, GRID_PIXEL, GRID_PIXEL)
    frame = pygame.Surface((WIN_W, WIN_H))  # 离屏帧，用于整体震屏偏移

    running = True
    while running:
        dt = clock.tick(FPS) / 1000.0
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                running = False
            elif event.type == pygame.KEYDOWN and event.key == pygame.K_d:
                board.force_deadlock()  # 隐藏测试键：强制死局验证自动洗牌
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                board.handle_click(event.pos, board_rect)

        board.update(dt)

        draw_background(frame)
        draw_title(frame, font)
        draw_score(frame, score_font, board.score)
        draw_stage(frame, board_rect)
        board.draw(frame, board_rect)
        board.draw_float_text(frame)

        # 震屏：整体画面随机偏移，幅度随剩余时间衰减
        dx = dy = 0
        if board.shake_t > 0:
            k = board.shake_t / SHAKE_DUR
            amp = max(1, int(SHAKE_AMP * k))
            dx = random.randint(-amp, amp)
            dy = random.randint(-amp, amp)
        screen.fill((18, 4, 10))
        screen.blit(frame, (dx, dy))

        pygame.display.flip()

    pygame.quit()
    sys.exit(0)


if __name__ == "__main__":
    main()
