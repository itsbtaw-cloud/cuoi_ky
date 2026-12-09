# -*- coding: utf-8 -*-
"""
Quản lý toàn bộ luồng màn hình theo cấu trúc Figma:
  01.  Video (Intro)
  02.1 Thu thập thông tin người chơi (họ tên + email)   -> InfoScreen
  02.2 Menu chọn chiến binh                              -> MenuScreen
  03.  Hướng dẫn thao tác (popup)                        -> TutorialPopup
  --   Kiểm tra camera / tư thế (bổ sung cho bản dùng webcam) -> ReadyScreen
  04.  Vào trận – Are you ready? (VS + đếm ngược 3)      -> VersusScreen
  05.  Chiến đấu (BattleScene)
  06a. Chiến đấu thua – Chơi lại
  06b. Chiến thắng + Bảng xếp hạng
"""

import math
import os
import random

import cv2
import pygame

from characters import CHARACTERS
from config import COLORS, H, INTRO_VIDEO_FILE, PREVIEW_H, PREVIEW_W, W
from leaderboard import compute_score
from player import EMAIL_MAX, NAME_MAX, PlayerProfile, validate_player
from renderer import render_boss, render_player
from ui_components import Button, clamp, draw_panel, draw_text, draw_wrapped, glow_circle


# ======================================================================
# 01. VIDEO (INTRO)
# ======================================================================
class VideoIntroScreen:
    """Phát file assets/intro.mp4 nếu có; ngược lại hiển thị intro động chuyên nghiệp."""

    def __init__(self, fonts, video_path=INTRO_VIDEO_FILE):
        self.fonts = fonts
        self.t = 0.0
        self.cap = None
        self.video_fps = 30.0
        self.frame_accum = 0.0
        self.frame_surf = None
        self.done = False
        self.fallback_dur = 6.0
        self.embers = [
            [random.uniform(0, W), random.uniform(0, H), random.uniform(25, 75), random.uniform(2, 5)]
            for _ in range(45)
        ]
        self.btn_skip = Button(
            (W - 196, H - 68, 172, 46),
            "BỎ QUA >>",
            fonts["sm"],
            bg=(48, 36, 86),
            hover_bg=(82, 62, 138),
            border=COLORS["gold"],
        )
        if video_path and os.path.isfile(video_path):
            cap = cv2.VideoCapture(video_path)
            if cap.isOpened():
                self.cap = cap
                fps = cap.get(cv2.CAP_PROP_FPS)
                if fps and fps > 1:
                    self.video_fps = fps
                self._read_next_frame()
            else:
                cap.release()

    def _read_next_frame(self):
        if self.cap is None:
            return
        ok, frame = self.cap.read()
        if not ok:
            self.close()
            self.done = True
            return
        frame = cv2.resize(frame, (W, H))
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        self.frame_surf = pygame.image.frombuffer(rgb.tobytes(), (W, H), "RGB")

    def close(self):
        if self.cap is not None:
            self.cap.release()
            self.cap = None

    def handle_event(self, event):
        if self.btn_skip.clicked(event):
            self.close()
            return "menu"
        if event.type == pygame.KEYDOWN and event.key in (pygame.K_SPACE, pygame.K_RETURN):
            self.close()
            return "menu"
        return None

    def update(self, dt):
        self.t += dt
        if self.cap is not None:
            self.frame_accum += dt
            step = 1.0 / self.video_fps
            while self.frame_accum >= step and self.cap is not None:
                self.frame_accum -= step
                self._read_next_frame()
            if self.done:
                return "menu"
        else:
            for e in self.embers:
                e[1] -= e[2] * dt
                e[0] += math.sin(self.t * 2 + e[1] * 0.02) * 14 * dt
                if e[1] < -10:
                    e[1] = H + 10
                    e[0] = random.uniform(0, W)
            if self.t >= self.fallback_dur:
                return "menu"
        return None

    def draw(self, screen, mouse_pos):
        if self.frame_surf is not None:
            screen.blit(self.frame_surf, (0, 0))
        else:
            # Intro động khi chưa bỏ file assets/intro.mp4 vào
            for y in range(0, H, 4):
                k = y / H
                pygame.draw.rect(
                    screen,
                    (int(14 + 28 * k), int(10 + 14 * k), int(30 + 36 * k)),
                    (0, y, W, 4),
                )
            pulse = 0.5 + 0.5 * math.sin(self.t * 2.5)
            glow_circle(screen, (W // 2, 310), int(180 + 25 * pulse), (180, 60, 50, 45))
            glow_circle(screen, (W // 2, 310), int(115 + 15 * pulse), (255, 180, 60, 40))

            for ex, ey, _sp, rad in self.embers:
                pygame.draw.circle(screen, (255, 190, 90), (int(ex), int(ey)), int(rad))

            draw_text(
                screen,
                "TRUYỀN THUYẾT CỔ ĐÌNH",
                self.fonts["md"],
                COLORS["cyan"],
                (W // 2, 220),
                "center",
            )
            draw_text(
                screen,
                "NGHÊ VƯƠNG - HẮC ÁM",
                self.fonts["big"],
                COLORS["gold"],
                (W // 2, 305),
                "center",
                outline=(40, 14, 6),
                ow=4,
            )
            draw_text(
                screen,
                "Đánh Boss bằng chuyển động toàn thân — Theo dõi tay & chân trực tiếp qua Camera",
                self.fonts["md"],
                COLORS["text"],
                (W // 2, 390),
                "center",
            )
            # Thanh tiến trình intro
            pr = clamp(self.t / self.fallback_dur, 0, 1)
            pygame.draw.rect(screen, (36, 30, 56), (440, 465, 400, 10), border_radius=5)
            pygame.draw.rect(screen, COLORS["gold"], (440, 465, int(400 * pr), 10), border_radius=5)
            draw_text(
                screen,
                "Nhấn SPACE hoặc BỎ QUA để vào chọn chiến binh  (có thể đặt video tại assets/intro.mp4)",
                self.fonts["xs"],
                COLORS["muted"],
                (W // 2, 500),
                "center",
            )

        self.btn_skip.draw(screen, mouse_pos)


# ======================================================================
# 03. HƯỚNG DẪN THAO TÁC (POPUP)
# ======================================================================
class TutorialPopup:
    """Popup hướng dẫn thao tác (mở từ Menu, Ready hoặc tạm dừng ngay trong Chiến đấu)."""

    def __init__(self, fonts):
        self.fonts = fonts
        self.visible = False
        self.panel_rect = pygame.Rect(150, 72, 980, 576)
        self.btn_close = Button(
            (self.panel_rect.right - 52, self.panel_rect.top + 16, 36, 36),
            "X",
            fonts["md"],
            bg=(80, 34, 44),
            hover_bg=(130, 46, 58),
            border=(210, 120, 130),
        )
        self.btn_ok = Button(
            (W // 2 - 110, self.panel_rect.bottom - 62, 220, 44),
            "ĐÃ HIỂU!",
            fonts["md"],
            bg=(46, 98, 72),
            hover_bg=(62, 138, 98),
            border=COLORS["green"],
        )

    def open(self):
        self.visible = True

    def close(self):
        self.visible = False

    def handle_event(self, event):
        if not self.visible:
            return False
        if self.btn_close.clicked(event) or self.btn_ok.clicked(event):
            self.visible = False
            return True
        if event.type == pygame.KEYDOWN and event.key in (pygame.K_ESCAPE, pygame.K_RETURN, pygame.K_SPACE, pygame.K_h):
            self.visible = False
            return True
        # Chặn click xuyên xuống màn hình bên dưới
        if event.type == pygame.MOUSEBUTTONDOWN:
            if not self.panel_rect.collidepoint(event.pos):
                self.visible = False
            return True
        return False

    @staticmethod
    def _draw_stick_icon(surf, cx, cy, mode):
        """Vẽ minh họa động tác trực quan bằng hình người que."""
        col = (235, 240, 255)
        hi = COLORS["gold"]
        # Đầu & thân
        pygame.draw.circle(surf, col, (cx, cy - 36), 11, 2)
        pygame.draw.line(surf, col, (cx, cy - 25), (cx, cy + 10), 3)

        if mode == "punch":
            # Một tay giơ lên rồi vung xuống; chân không cần giữ yên
            pygame.draw.line(surf, COLORS["green"], (cx, cy + 10), (cx - 12, cy + 44), 3)
            pygame.draw.line(surf, COLORS["green"], (cx, cy + 10), (cx + 12, cy + 44), 3)
            pygame.draw.line(surf, col, (cx, cy - 16), (cx - 20, cy + 6), 3)
            pygame.draw.line(surf, hi, (cx, cy - 16), (cx + 22, cy - 42), 4)
            pygame.draw.polygon(surf, hi, [(cx + 28, cy - 16), (cx + 20, cy - 26), (cx + 36, cy - 26)])
        elif mode == "block":
            # Đặt chéo 2 tay hình chữ X trước ngực
            pygame.draw.line(surf, col, (cx, cy + 10), (cx - 12, cy + 44), 3)
            pygame.draw.line(surf, col, (cx, cy + 10), (cx + 12, cy + 44), 3)
            pygame.draw.line(surf, COLORS["cyan"], (cx - 18, cy - 18), (cx + 18, cy + 2), 4)
            pygame.draw.line(surf, COLORS["cyan"], (cx + 18, cy - 18), (cx - 18, cy + 2), 4)
            pygame.draw.circle(surf, (110, 236, 255), (cx, cy - 8), 28, 2)
        elif mode == "dodge":
            # Bước chân sang trái/phải
            pygame.draw.line(surf, COLORS["orange"], (cx, cy + 10), (cx - 26, cy + 42), 4)
            pygame.draw.line(surf, COLORS["orange"], (cx, cy + 10), (cx + 22, cy + 42), 4)
            pygame.draw.line(surf, col, (cx, cy - 16), (cx - 18, cy + 4), 3)
            pygame.draw.line(surf, col, (cx, cy - 16), (cx + 18, cy + 4), 3)
            # Mũi tên hai bên chân
            pygame.draw.line(surf, COLORS["green"], (cx - 38, cy + 36), (cx - 24, cy + 36), 3)
            pygame.draw.line(surf, COLORS["green"], (cx + 24, cy + 36), (cx + 38, cy + 36), 3)
        elif mode == "ulti":
            # Cả 2 tay giơ cao qua đầu
            pygame.draw.line(surf, col, (cx, cy + 10), (cx - 12, cy + 44), 3)
            pygame.draw.line(surf, col, (cx, cy + 10), (cx + 12, cy + 44), 3)
            pygame.draw.line(surf, (255, 160, 240), (cx, cy - 16), (cx - 18, cy - 52), 4)
            pygame.draw.line(surf, (255, 160, 240), (cx, cy - 16), (cx + 18, cy - 52), 4)
            pygame.draw.circle(surf, COLORS["gold"], (cx, cy - 54), 10, 2)

    def draw(self, screen, mouse_pos):
        if not self.visible:
            return
        veil = pygame.Surface((W, H), pygame.SRCALPHA)
        veil.fill((6, 4, 14, 205))
        screen.blit(veil, (0, 0))

        p = self.panel_rect
        draw_panel(screen, p, (22, 17, 42, 248), COLORS["gold"], bw=2, radius=18)
        draw_text(screen, "HƯỚNG DẪN THAO TÁC", self.fonts["lg"], COLORS["gold"], (p.centerx, p.top + 38), "center")
        draw_text(
            screen,
            "Đứng cách camera khoảng 2 – 2.5 mét để camera thấy rõ cơ thể (chân hỗ trợ di chuyển và né)",
            self.fonts["sm"],
            COLORS["cyan"],
            (p.centerx, p.top + 74),
            "center",
        )

        cards = [
            (
                "punch",
                "1. ĐÁNH THƯỜNG (Bắn Mực)",
                COLORS["gold"],
                "Giơ 1 tay lên ngang vai rồi hạ tay xuống nhanh để đánh. Có thể đánh khi đang bước hoặc di chuyển; không cần giữ hai chân đứng yên.",
            ),
            (
                "block",
                "2. PHÒNG THỦ (Giảm 70% ST)",
                COLORS["cyan"],
                "Đặt 2 tay bắt chéo hình chữ X trước ngực và giữ nguyên để tạo khiên hộ thể. Dùng để đỡ chiêu Đấm Đất (không thể né) hoặc khi không kịp né Khè Lửa.",
            ),
            (
                "dodge",
                "3. DI CHUYỂN & NÉ (Tracking Chân)",
                COLORS["green"],
                "Camera theo dõi chuyển động phần chân của bạn. Bước sang Trái / Phải để đưa nhân vật ra khỏi Vòng Lửa dưới sàn (vòng chuyển xanh = an toàn, +15 năng lượng).",
            ),
            (
                "ulti",
                "4. KỸ NĂNG ULTI (260 ST + Choáng)",
                (255, 155, 235),
                "Khi thanh năng lượng đầy 100%, giơ CẢ HAI TAY cao qua đầu và giữ 0.4 giây để tung Bão Mực Ánh Sáng gây sát thương lớn và làm Nghê Vương choáng 3 giây.",
            ),
        ]

        cw, ch = 448, 168
        start_x, start_y = p.left + 34, p.top + 104
        for idx, (mode, title, col, desc) in enumerate(cards):
            cx_card = start_x + (idx % 2) * (cw + 16)
            cy_card = start_y + (idx // 2) * (ch + 16)
            rect = pygame.Rect(cx_card, cy_card, cw, ch)
            draw_panel(screen, rect, (32, 26, 56, 235), col, bw=2, radius=14)
            # Khung icon bên trái
            icon_box = pygame.Rect(rect.left + 12, rect.top + 16, 102, 136)
            pygame.draw.rect(screen, (20, 16, 36), icon_box, border_radius=10)
            self._draw_stick_icon(screen, icon_box.centerx, icon_box.centery + 8, mode)
            # Nội dung bên phải
            draw_text(screen, title, self.fonts["sm"], col, (rect.left + 126, rect.top + 16))
            draw_wrapped(
                screen,
                desc,
                self.fonts["xs"],
                COLORS["text"],
                rect.left + 126,
                rect.top + 44,
                width_chars=41,
                line_h=19,
                anchor="topleft",
            )

        # Thanh bàn phím dự phòng
        kb_rect = pygame.Rect(p.left + 34, p.bottom - 108, p.w - 68, 34)
        draw_panel(screen, kb_rect, (18, 14, 34, 220), (85, 76, 120), bw=1, radius=8)
        draw_text(
            screen,
            "Bàn phím dự phòng:  [J] Đánh   |   [K] Giữ Thủ   |   [A / D] Di chuyển né   |   [U] Ulti   |   [C] Hiệu chỉnh   |   [F1] Debug",
            self.fonts["xs"],
            COLORS["muted"],
            kb_rect.center,
            "center",
        )

        self.btn_close.draw(screen, mouse_pos)
        self.btn_ok.draw(screen, mouse_pos)


# ======================================================================
# 02.1 THU THẬP THÔNG TIN NGƯỜI CHƠI
# ======================================================================
class InfoScreen:
    """Form nhập họ tên + email nhận thưởng, hiển thị trước màn chọn chiến binh."""

    def __init__(self, bg, fonts):
        self.bg = bg
        self.fonts = fonts
        self.name = ""
        self.email = ""
        self.focus = "name"
        self.error = ""
        self.t = 0.0

        self.card = pygame.Rect((W - 500) // 2, 184, 500, 366)
        x, w = self.card.left + 36, self.card.w - 72
        self.name_rect = pygame.Rect(x, self.card.top + 104, w, 46)
        self.email_rect = pygame.Rect(x, self.card.top + 198, w, 46)
        self.btn_next = Button(
            (x, self.card.top + 292, w, 52),
            "TIẾP TỤC  >>",
            fonts["md"],
            bg=(176, 116, 24),
            hover_bg=(218, 150, 34),
            border=COLORS["gold"],
            fg=(255, 250, 232),
        )

    # -- vòng đời ------------------------------------------------------
    def open(self, clear=False):
        """Mở form. clear=True: xoá thông tin cũ (đổi người chơi)."""
        if clear:
            self.name = ""
            self.email = ""
        self.focus = "name"
        self.error = ""
        self.t = 0.0
        pygame.key.start_text_input()

    def close(self):
        pygame.key.stop_text_input()

    @property
    def profile(self):
        return PlayerProfile(self.name.strip(), self.email.strip())

    # -- xử lý sự kiện -------------------------------------------------
    def _submit(self):
        ok, field, msg = validate_player(self.name, self.email)
        if not ok:
            self.error = msg
            self.focus = field
            return None
        self.error = ""
        return "submit"

    def _type(self, text):
        if self.focus == "name":
            for ch in text:
                if ch.isprintable() and len(self.name) < NAME_MAX:
                    self.name += ch
        else:
            for ch in text:
                if ch.isprintable() and not ch.isspace() and len(self.email) < EMAIL_MAX:
                    self.email += ch
        self.error = ""

    def handle_event(self, event):
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.btn_next.rect.collidepoint(event.pos):
                return self._submit()
            if self.name_rect.collidepoint(event.pos):
                self.focus = "name"
            elif self.email_rect.collidepoint(event.pos):
                self.focus = "email"
        elif event.type == pygame.TEXTINPUT:
            self._type(event.text)
        elif event.type == pygame.KEYDOWN:
            if event.key == pygame.K_BACKSPACE:
                if self.focus == "name":
                    self.name = self.name[:-1]
                else:
                    self.email = self.email[:-1]
                self.error = ""
            elif event.key in (pygame.K_TAB, pygame.K_UP, pygame.K_DOWN):
                self.focus = "email" if self.focus == "name" else "name"
            elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                if self.focus == "name" and self.name.strip():
                    self.focus = "email"
                else:
                    return self._submit()
        return None

    def update(self, dt):
        self.t += dt

    # -- vẽ ------------------------------------------------------------
    def _draw_field(self, screen, rect, label, placeholder, value, focused):
        draw_text(screen, label, self.fonts["xs"], COLORS["gold"], (rect.left, rect.top - 22))
        pygame.draw.rect(screen, (42, 37, 56), rect, border_radius=12)
        pygame.draw.rect(
            screen,
            COLORS["gold"] if focused else (79, 72, 104),
            rect,
            2 if focused else 1,
            border_radius=12,
        )
        inner = rect.inflate(-24, -4)
        screen.set_clip(inner)
        if value:
            caret = "|" if (focused and int(self.t * 2) % 2 == 0) else ""
            txt = value + caret
            overflow = self.fonts["sm"].size(txt)[0] > inner.w
            draw_text(
                screen,
                txt,
                self.fonts["sm"],
                COLORS["text"],
                inner.midright if overflow else inner.midleft,
                "midright" if overflow else "midleft",
            )
        else:
            draw_text(screen, placeholder, self.fonts["sm"], COLORS["muted"], inner.midleft, "midleft")
            if focused and int(self.t * 2) % 2 == 0:
                pygame.draw.line(screen, COLORS["gold"], (inner.left, inner.top + 8), (inner.left, inner.bottom - 8), 2)
        screen.set_clip(None)

    def draw(self, screen, mouse_pos):
        screen.blit(self.bg, (0, 0))
        veil = pygame.Surface((W, H), pygame.SRCALPHA)
        veil.fill((10, 8, 22, 200))
        screen.blit(veil, (0, 0))

        draw_text(
            screen, "Thế giới đang gặp nguy hiểm!", self.fonts["lg"], COLORS["text"],
            (W // 2, 62), "center", outline=(20, 10, 30), ow=3,
        )
        draw_text(screen, "Bạn là chiến binh?", self.fonts["sm"], COLORS["muted"], (W // 2, 108), "center")
        draw_text(screen, "Hãy nhập thông tin của bạn", self.fonts["sm"], COLORS["gold"], (W // 2, 146), "center")

        draw_panel(screen, self.card, (31, 27, 43, 240), (79, 72, 104), bw=2, radius=16)
        draw_text(screen, "Thông tin người chơi", self.fonts["md"], COLORS["text"], (self.card.centerx, self.card.top + 40), "center")

        self._draw_field(screen, self.name_rect, "Họ và tên", "Nhập họ và tên của bạn", self.name, self.focus == "name")
        self._draw_field(screen, self.email_rect, "Email nhận thưởng", "Nhập email để nhận thưởng", self.email, self.focus == "email")

        if self.error:
            draw_text(screen, self.error, self.fonts["xs"], COLORS["red"], (self.card.centerx, self.card.top + 268), "center")

        self.btn_next.draw(screen, mouse_pos)
        draw_text(
            screen,
            "Vui lòng nhập đầy đủ họ tên và email để tiếp tục   |   TAB: đổi ô   ·   ENTER: tiếp tục",
            self.fonts["xs"],
            COLORS["muted"],
            (W // 2, self.card.bottom + 28),
            "center",
        )


# ======================================================================
# 02.2 MENU CHỌN CHIẾN BINH
# ======================================================================
class MenuScreen:
    """Màn hình chọn chiến binh: hỗ trợ Họa Sĩ Mực và Sinh Viên Kiến Trúc."""

    def __init__(self, bg, fonts):
        self.bg = bg
        self.fonts = fonts
        self.player_name = ""
        self.selected_idx = 0
        self.t = 0.0
        self.toast = ""
        self.toast_timer = 0.0

        self.card_rects = []
        card_w, card_h = 186, 290
        start_x, start_y = 48, 136
        for i in range(len(CHARACTERS)):
            self.card_rects.append(pygame.Rect(start_x + i * (card_w + 16), start_y, card_w, card_h))

        self.btn_tutorial = Button(
            (48, 456, 260, 52),
            "HƯỚNG DẪN THAO TÁC",
            fonts["sm"],
            bg=(40, 36, 76),
            hover_bg=(66, 58, 120),
            border=COLORS["cyan"],
        )
        self.btn_intro = Button(
            (324, 456, 200, 52),
            "XEM LẠI INTRO",
            fonts["sm"],
            bg=(38, 30, 62),
            hover_bg=(60, 48, 96),
            border=(120, 110, 160),
        )
        self.btn_switch = Button(
            (540, 456, 200, 52),
            "ĐỔI NGƯỜI CHƠI",
            fonts["sm"],
            bg=(38, 30, 62),
            hover_bg=(60, 48, 96),
            border=(120, 110, 160),
        )
        self.btn_play = Button(
            (870, 560, 354, 66),
            "VÀO TRẬN  >>",
            fonts["lg"],
            bg=(176, 116, 24),
            hover_bg=(218, 150, 34),
            border=COLORS["gold"],
            fg=(255, 250, 232),
            radius=14,
        )

    @property
    def selected_character(self):
        return CHARACTERS[self.selected_idx]

    def handle_event(self, event):
        if self.btn_tutorial.clicked(event):
            return "open_tutorial"
        if self.btn_intro.clicked(event):
            return "video"
        if self.btn_switch.clicked(event):
            return "info"
        if self.btn_play.clicked(event):
            return "ready"
        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_RETURN, pygame.K_SPACE):
                return "ready"
            if event.key in (pygame.K_LEFT, pygame.K_a):
                unlocked = [idx for idx, c in enumerate(CHARACTERS) if c.unlocked]
                if unlocked:
                    pos = unlocked.index(self.selected_idx) if self.selected_idx in unlocked else 0
                    self.selected_idx = unlocked[(pos - 1) % len(unlocked)]
            elif event.key in (pygame.K_RIGHT, pygame.K_d):
                unlocked = [idx for idx, c in enumerate(CHARACTERS) if c.unlocked]
                if unlocked:
                    pos = unlocked.index(self.selected_idx) if self.selected_idx in unlocked else 0
                    self.selected_idx = unlocked[(pos + 1) % len(unlocked)]
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for i, rect in enumerate(self.card_rects):
                if rect.collidepoint(event.pos):
                    ch = CHARACTERS[i]
                    if ch.unlocked:
                        self.selected_idx = i
                    else:
                        self.toast = "%s chưa mở khóa — hãy chọn Họa Sĩ Mực hoặc Sinh Viên Kiến Trúc!" % ch.name
                        self.toast_timer = 2.6
        return None

    def update(self, dt):
        self.t += dt
        if self.toast_timer > 0:
            self.toast_timer = max(0.0, self.toast_timer - dt)

    def draw(self, screen, mouse_pos):
        screen.blit(self.bg, (0, 0))
        veil = pygame.Surface((W, H), pygame.SRCALPHA)
        veil.fill((10, 8, 22, 195))
        screen.blit(veil, (0, 0))

        # Header
        draw_text(
            screen,
            "CHỌN CHIẾN BINH",
            self.fonts["big"],
            COLORS["gold"],
            (48, 34),
            outline=(34, 16, 6),
            ow=3,
        )
        draw_text(
            screen,
            "Chọn Họa Sĩ Mực hoặc Sinh Viên Kiến Trúc — các chiến binh khác sẽ được bổ sung sau",
            self.fonts["sm"],
            COLORS["muted"],
            (50, 102),
        )
        if self.player_name:
            draw_text(
                screen,
                "Người chơi: %s" % self.player_name,
                self.fonts["sm"],
                COLORS["cyan"],
                (W - 48, 48),
                "topright",
            )

        # 4 thẻ chiến binh
        for i, (ch, rect) in enumerate(zip(CHARACTERS, self.card_rects)):
            selected = i == self.selected_idx
            hov = rect.collidepoint(mouse_pos)
            if ch.unlocked:
                bd = COLORS["gold"] if selected else (COLORS["cyan"] if hov else (120, 110, 165))
                bg = (36, 30, 66, 240) if selected else (26, 22, 48, 225)
            else:
                bd = (86, 80, 112)
                bg = (20, 18, 34, 210)
            draw_panel(screen, rect, bg, bd, bw=3 if selected else 2, radius=14)

            # Vẽ hình nhân vật thu nhỏ
            spr = render_player(ch, t=self.t if selected else 0.0, facing_front=True)
            spr_sm = pygame.transform.smoothscale(spr, (150, 173))
            if not ch.unlocked:
                spr_sm.set_alpha(95)
            screen.blit(spr_sm, (rect.centerx - 75, rect.top + 12))

            name_font = self.fonts["xs"] if len(ch.name) > 15 else self.fonts["sm"]
            draw_text(
                screen,
                ch.name,
                name_font,
                COLORS["gold"] if selected else (COLORS["text"] if ch.unlocked else (130, 125, 150)),
                (rect.centerx, rect.bottom - 76),
                "center",
            )
            draw_text(
                screen,
                ch.title,
                self.fonts["xs"],
                COLORS["cyan"] if ch.unlocked else (120, 115, 140),
                (rect.centerx, rect.bottom - 52),
                "center",
            )

            badge_rect = pygame.Rect(rect.left + 20, rect.bottom - 36, rect.w - 40, 24)
            if selected:
                pygame.draw.rect(screen, (36, 98, 62), badge_rect, border_radius=6)
                draw_text(screen, "ĐANG CHỌN", self.fonts["xs"], COLORS["green"], badge_rect.center, "center")
            elif not ch.unlocked:
                pygame.draw.rect(screen, (52, 46, 72), badge_rect, border_radius=6)
                draw_text(screen, "ĐÃ KHÓA", self.fonts["xs"], (165, 158, 188), badge_rect.center, "center")

        # Bảng thông tin chi tiết & chỉ số HP/Damage (bên phải)
        ch = self.selected_character
        info = pygame.Rect(870, 136, 354, 412)
        draw_panel(screen, info, (24, 19, 44, 240), COLORS["gold"], bw=2, radius=16)
        title_font = self.fonts["md"] if len(ch.name) > 15 else self.fonts["lg"]
        draw_text(screen, ch.name, title_font, COLORS["gold"], (info.centerx, info.top + 30), "center")
        draw_text(screen, ch.title, self.fonts["sm"], COLORS["cyan"], (info.centerx, info.top + 62), "center")

        draw_wrapped(
            screen,
            ch.description,
            self.fonts["xs"],
            COLORS["text"],
            info.left + 22,
            info.top + 90,
            width_chars=42,
            line_h=19,
            anchor="topleft",
        )

        # Chỉ số HP & sát thương chi tiết để kiểm thử
        stats = [
            ("MÁU TỐI ĐA (HP)", "%d HP" % ch.max_hp, COLORS["green"]),
            ("ĐÁNH THƯỜNG (NORMAL)", "%d ST | %s" % (ch.punch_damage, ch.weapon_desc), COLORS["gold"]),
            ("ĐÁNH MẠNH (HEAVY)", "%d ST | %s" % (ch.heavy_damage, getattr(ch, "heavy_desc", "Trọng kích")), COLORS["orange"]),
            ("CHIÊU ULTI", "%d ST | %s" % (ch.ulti_damage, ch.ulti_desc), (255, 160, 235)),
            ("PHÒNG THỦ (GUARD)", "Chéo tay trước ngực (-70% ST)", COLORS["cyan"]),
        ]
        y_st = info.top + 190
        for label, val, col in stats:
            row = pygame.Rect(info.left + 18, y_st, info.w - 36, 38)
            draw_panel(screen, row, (34, 28, 60, 220), (80, 72, 114), bw=1, radius=8)
            draw_text(screen, label, self.fonts["xs"], COLORS["muted"], (row.left + 10, row.top + 5))
            draw_text(screen, val, self.fonts["xs"], col, (row.left + 10, row.top + 20))
            y_st += 42

        # Nút chức năng
        self.btn_tutorial.draw(screen, mouse_pos)
        self.btn_intro.draw(screen, mouse_pos)
        self.btn_switch.draw(screen, mouse_pos)
        self.btn_play.draw(screen, mouse_pos)

        # Thông báo khi bấm vào nhân vật bị khóa
        if self.toast_timer > 0 and self.toast:
            tb = pygame.Rect(48, 536, 792, 42)
            draw_panel(screen, tb, (72, 34, 24, 235), COLORS["orange"], bw=2, radius=10)
            draw_text(screen, self.toast, self.fonts["sm"], COLORS["orange"], tb.center, "center")

        draw_text(
            screen,
            "Nhấn SPACE / ENTER hoặc bấm VÀO TRẬN để sang màn hình chuẩn bị",
            self.fonts["xs"],
            COLORS["muted"],
            (48, H - 30),
        )


# ======================================================================
# KIỂM TRA CAMERA (bước chuẩn bị trước màn 04, dành cho bản chơi bằng webcam)
# ======================================================================
class ReadyScreen:
    """Màn hình kiểm tra camera: nhận diện người chơi, chân & hiệu chỉnh trước khi vào màn 04."""

    def __init__(self, bg, fonts, cam, keyboard_only):
        self.bg = bg
        self.fonts = fonts
        self.cam = cam
        self.keyboard_only = keyboard_only
        self.ready_t = 0.0
        self.ready_need = 2.5

        self.btn_start = Button(
            (720, 486, 260, 54),
            "BẮT ĐẦU NGAY (SPACE)",
            fonts["sm"],
            bg=(46, 112, 74),
            hover_bg=(60, 148, 96),
            border=COLORS["green"],
        )
        self.btn_recal = Button(
            (720, 554, 180, 42),
            "HIỆU CHỈNH (C)",
            fonts["xs"],
        )
        self.btn_help = Button(
            (912, 554, 150, 42),
            "HƯỚNG DẪN",
            fonts["xs"],
            border=COLORS["cyan"],
        )
        self.btn_back = Button(
            (48, 28, 150, 40),
            "<< CHỌN LẠI",
            fonts["xs"],
        )

    def reset(self):
        self.ready_t = 0.0
        if self.cam:
            self.cam.tracker.recalibrate()

    def handle_event(self, event):
        if self.btn_back.clicked(event):
            return "menu"
        if self.btn_help.clicked(event):
            return "open_tutorial"
        if self.btn_recal.clicked(event):
            self.reset()
            return None
        if self.btn_start.clicked(event):
            return "versus"
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_SPACE:
                return "versus"
            if event.key == pygame.K_c:
                self.reset()
            if event.key == pygame.K_ESCAPE:
                return "menu"
        return None

    def update(self, dt, inp):
        if not self.keyboard_only:
            if inp["present"]:
                self.ready_t += dt
                if self.ready_t >= self.ready_need:
                    return "versus"
            else:
                self.ready_t = max(0.0, self.ready_t - dt * 1.5)
        return None

    def draw(self, screen, mouse_pos, character, notice=""):
        screen.blit(self.bg, (0, 0))
        veil = pygame.Surface((W, H), pygame.SRCALPHA)
        veil.fill((8, 6, 18, 210))
        screen.blit(veil, (0, 0))

        self.btn_back.draw(screen, mouse_pos)

        draw_text(
            screen,
            "KIỂM TRA CAMERA",
            self.fonts["big"],
            COLORS["gold"],
            (W // 2, 76),
            "center",
            outline=(40, 18, 6),
            ow=4,
        )
        draw_text(
            screen,
            "Chiến binh: %s   |   Đối thủ: NGHÊ VƯƠNG - HẮC ÁM" % character.name,
            self.fonts["sm"],
            COLORS["cyan"],
            (W // 2, 126),
            "center",
        )

        # Khung Camera lớn bên trái
        cam_box = pygame.Rect(140, 174, 520, 390)
        draw_panel(screen, cam_box, (14, 12, 26, 240), COLORS["cyan"], bw=3, radius=14)
        arr = self.cam.get_preview() if self.cam else None
        if arr is not None:
            surf = pygame.image.frombuffer(arr.tobytes(), (PREVIEW_W, PREVIEW_H), "RGB")
            scaled = pygame.transform.smoothscale(surf, (cam_box.w - 16, cam_box.h - 16))
            screen.blit(scaled, (cam_box.left + 8, cam_box.top + 8))
        else:
            msg = (
                "Chế độ bàn phím — Nhấn SPACE hoặc bấm BẮT ĐẦU NGAY"
                if self.keyboard_only
                else (self.cam.error if (self.cam and self.cam.error) else (self.cam.status if self.cam else ""))
            )
            draw_wrapped(screen, msg, self.fonts["sm"], COLORS["orange"] if (self.cam and self.cam.error) else COLORS["text"], cam_box.centerx, cam_box.centery - 24, 42, 24)
            if notice:
                draw_wrapped(screen, notice, self.fonts["xs"], COLORS["red"], cam_box.centerx, cam_box.centery + 45, 50, 18)

        # Bảng kiểm tra tư thế bên phải
        info = pygame.Rect(692, 174, 448, 440)
        draw_panel(screen, info, (24, 19, 44, 235), (110, 96, 150), bw=2, radius=14)
        draw_text(screen, "KIỂM TRA TƯ THẾ CAMERA", self.fonts["md"], COLORS["gold"], (info.centerx, info.top + 28), "center")

        present = self.keyboard_only or (self.cam is not None and self.cam.tracker.present)
        legs_ok = self.keyboard_only or (self.cam is not None and self.cam.tracker.legs_ok)

        checks = [
            ("Nhận diện người chơi", present, "Hãy đứng vào giữa khung hình camera"),
            ("Nhận diện chân để né", legs_ok, "Lùi ra khoảng 2 – 2.5m để thấy đầu gối / cổ chân"),
            ("Đánh thường bằng tay", present, "Giơ 1 tay lên rồi hạ xuống; vẫn đánh được khi đang bước"),
        ]
        y_c = info.top + 66
        for title, ok, hint in checks:
            c = COLORS["green"] if ok else COLORS["orange"]
            mark = "[OK]" if ok else "[..]"
            draw_text(screen, "%s  %s" % (mark, title), self.fonts["sm"], c, (info.left + 24, y_c))
            draw_text(screen, hint, self.fonts["xs"], COLORS["muted"], (info.left + 68, y_c + 22))
            y_c += 56

        # Thanh đếm ngược tự động vào trận
        bar_rect = pygame.Rect(info.left + 24, info.top + 244, info.w - 48, 22)
        pygame.draw.rect(screen, (36, 30, 56), bar_rect, border_radius=11)
        pr = clamp(self.ready_t / self.ready_need, 0, 1)
        pygame.draw.rect(screen, COLORS["cyan"], (bar_rect.left, bar_rect.top, int(bar_rect.w * pr), bar_rect.h), border_radius=11)
        if not self.keyboard_only and present:
            rem = max(1, math.ceil(self.ready_need - self.ready_t))
            draw_text(screen, "Vào trận sau %d..." % rem, self.fonts["sm"], COLORS["cyan"], (info.centerx, bar_rect.bottom + 18), "center")
        elif self.keyboard_only:
            draw_text(screen, "Chế độ bàn phím đã sẵn sàng!", self.fonts["sm"], COLORS["green"], (info.centerx, bar_rect.bottom + 18), "center")
        else:
            draw_text(screen, "Đang chờ nhận diện người chơi...", self.fonts["sm"], COLORS["muted"], (info.centerx, bar_rect.bottom + 18), "center")

        self.btn_start.draw(screen, mouse_pos)
        self.btn_recal.draw(screen, mouse_pos)
        self.btn_help.draw(screen, mouse_pos)


# ======================================================================
# 04. VÀO TRẬN – ARE YOU READY?
# ======================================================================
class VersusScreen:
    """Màn hình đối đầu: chiến binh (trái) vs Nghê Hắc Ám (phải), thanh HP và đếm ngược 3 giây.

    Bố cục bám theo frame Figma 04 (1440x900) quy đổi sang 1280x720.
    """

    DURATION = 3.0

    def __init__(self, fonts):
        self.fonts = fonts
        self.t = 0.0
        # Nền phe quái vật: đa giác chéo (Figma: x 860 -> 560 trên khung 1440 rộng)
        self.boss_poly = [(764, 0), (W, 0), (W, H), (498, H)]

    def reset(self):
        self.t = 0.0

    def handle_event(self, event):
        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_SPACE, pygame.K_RETURN):
                return "battle"
            if event.key == pygame.K_ESCAPE:
                return "menu"
        return None

    def update(self, dt):
        self.t += dt
        if self.t >= self.DURATION:
            return "battle"
        return None

    def _draw_tag(self, screen, rect, name, badge, badge_col, hp_col, hp_ratio=1.0):
        draw_panel(screen, rect, (22, 18, 38, 235), (110, 96, 150), bw=2, radius=12)
        name_font = self.fonts["sm"] if len(name) > 15 else self.fonts["md"]
        draw_text(screen, name, name_font, COLORS["text"], (rect.left + 18, rect.top + 12))
        bw, bh = 92, 22
        badge_rect = pygame.Rect(rect.right - 18 - bw, rect.top + 13, bw, bh)
        pygame.draw.rect(screen, badge_col, badge_rect, border_radius=6)
        draw_text(screen, badge, self.fonts["xs"], (255, 250, 240), badge_rect.center, "center")
        bar = pygame.Rect(rect.left + 18, rect.top + 42, rect.w - 36, 10)
        pygame.draw.rect(screen, (40, 34, 60), bar, border_radius=5)
        pygame.draw.rect(screen, hp_col, (bar.left, bar.top, int(bar.w * hp_ratio), bar.h), border_radius=5)

    def draw(self, screen, mouse_pos, character):
        # Nền: phe người chơi (trái) và phe quái vật (phải, cắt chéo)
        screen.fill((14, 20, 44))
        pygame.draw.polygon(screen, (52, 14, 32), self.boss_poly)
        pygame.draw.line(screen, COLORS["gold_dark"], (764, 0), (498, H), 8)
        pygame.draw.line(screen, COLORS["gold"], (770, 0), (504, H), 2)

        # Boss (phải)
        boss = render_boss(self.t, "idle", "fire", 0.0, 1.0, 0.0, 0.0)
        boss = pygame.transform.smoothscale(boss, (608, 496))
        screen.blit(boss, (686, 128))

        # Người chơi (trái)
        spr = render_player(character, t=self.t)
        spr = pygame.transform.smoothscale(spr, (416, 480))
        screen.blit(spr, (80, 152))

        # Tiêu đề
        draw_text(
            screen, "ARE YOU READY?", self.fonts["big"], COLORS["gold"],
            (53, 29), outline=(40, 18, 6), ow=4,
        )
        draw_text(
            screen,
            "Chiến binh %s sắp đối đầu Nghê Hắc Ám" % character.name,
            self.fonts["sm"],
            COLORS["cyan"],
            (56, 100),
        )

        # Tag Boss (trên phải) và tag người chơi (dưới trái)
        self._draw_tag(screen, pygame.Rect(889, 32, 338, 67), "Nghê Hắc Ám", "BOSS", (150, 36, 44), COLORS["red"])
        self._draw_tag(screen, pygame.Rect(53, 621, 338, 67), character.name, "NGƯỜI CHƠI", (36, 98, 62), COLORS["green"])

        # VS ở giữa
        pulse = 1.0 + 0.06 * math.sin(self.t * 6.0)
        r = int(44 * pulse)
        glow_circle(screen, (640, 360), r + 14, (255, 212, 86, 60))
        pygame.draw.circle(screen, (24, 18, 40), (640, 360), r)
        pygame.draw.circle(screen, COLORS["gold"], (640, 360), r, 4)
        draw_text(screen, "VS", self.fonts["lg"], COLORS["gold"], (640, 360), "center", outline=(40, 18, 6), ow=2)

        # Đếm ngược
        remain = max(1, math.ceil(self.DURATION - self.t))
        draw_text(
            screen,
            "Trận đấu bắt đầu sau %d…" % remain,
            self.fonts["md"],
            COLORS["text"],
            (640, 668),
            "center",
            outline=(10, 8, 20),
            ow=2,
        )
        draw_text(screen, "SPACE: vào ngay   ·   ESC: chọn lại", self.fonts["xs"], COLORS["muted"], (640, 698), "center")


# ======================================================================
# 06A. CHIẾN ĐẤU THUA – CHƠI LẠI
# ======================================================================
class LoseScreen:
    def __init__(self, fonts):
        self.fonts = fonts
        self.btn_retry = Button(
            (W // 2 - 230, 510, 210, 56),
            "CHƠI LẠI (R)",
            fonts["md"],
            bg=(156, 46, 46),
            hover_bg=(198, 62, 62),
            border=(255, 140, 140),
        )
        self.btn_menu = Button(
            (W // 2 + 20, 510, 210, 56),
            "CHỌN CHIẾN BINH",
            fonts["md"],
            bg=(46, 38, 80),
            hover_bg=(70, 58, 118),
            border=COLORS["border"],
        )

    def handle_event(self, event):
        if self.btn_retry.clicked(event):
            return "retry"
        if self.btn_menu.clicked(event):
            return "menu"
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_r:
                return "retry"
            if event.key == pygame.K_ESCAPE:
                return "menu"
        return None

    def draw(self, screen, mouse_pos, stats):
        veil = pygame.Surface((W, H), pygame.SRCALPHA)
        veil.fill((22, 6, 12, 200))
        screen.blit(veil, (0, 0))

        draw_text(
            screen,
            "CHIẾN ĐẤU THUA!",
            self.fonts["huge"],
            COLORS["red"],
            (W // 2, 162),
            "center",
            outline=(45, 0, 0),
            ow=5,
        )
        draw_text(
            screen,
            "Nghê Vương vẫn còn đứng vững — Hãy thử lại và tận dụng chéo tay phòng thủ!",
            self.fonts["md"],
            (255, 220, 220),
            (W // 2, 232),
            "center",
        )

        card = pygame.Rect(W // 2 - 280, 278, 560, 198)
        draw_panel(screen, card, (32, 18, 30, 235), (190, 82, 92), bw=2, radius=16)

        rows = [
            ("Chiến binh", stats["character"]),
            ("Sát thương đã gây", "%d ST  (Boss còn %d/%d HP)" % (stats["damage_dealt"], stats["boss_hp_left"], stats["boss_max_hp"])),
            ("Combo cao nhất", "x%d" % stats["max_combo"]),
            ("Né thành công", "%d lần" % stats["dodges"]),
            ("Thời gian trụ vững", "%.1f giây" % stats["time_sec"]),
        ]
        y = card.top + 22
        for k, v in rows:
            draw_text(screen, k, self.fonts["sm"], COLORS["muted"], (card.left + 28, y))
            draw_text(screen, v, self.fonts["sm"], COLORS["text"], (card.right - 28, y), "topright")
            y += 33

        self.btn_retry.draw(screen, mouse_pos)
        self.btn_menu.draw(screen, mouse_pos)


# ======================================================================
# 06B. CHIẾN THẮNG + BẢNG XẾP HẠNG
# ======================================================================
class WinScreen:
    def __init__(self, fonts, leaderboard):
        self.fonts = fonts
        self.leaderboard = leaderboard
        self.profile = PlayerProfile()
        self.saved = False
        self.saved_rank = None
        self.saved_entry = None
        self.score = 0
        self.stats = None

        self.btn_retry = Button(
            (110, 566, 210, 54),
            "CHƠI LẠI (R)",
            fonts["md"],
            bg=(176, 116, 24),
            hover_bg=(218, 150, 34),
            border=COLORS["gold"],
        )
        self.btn_menu = Button(
            (336, 566, 196, 54),
            "VỀ MENU",
            fonts["md"],
            bg=(46, 38, 80),
            hover_bg=(70, 58, 118),
            border=COLORS["border"],
        )

    def open(self, stats, profile=None):
        """Mở màn thắng và tự ghi điểm vào bảng xếp hạng bằng thông tin nhập ở màn 02.1."""
        self.stats = stats
        self.profile = profile or PlayerProfile()
        self.score = compute_score(
            stats["hp_left"],
            stats["max_hp"],
            stats["time_sec"],
            stats["max_combo"],
            stats["dodges"],
        )
        self.saved = False
        self.saved_rank = None
        self.saved_entry = None
        self._do_save()

    def _do_save(self):
        if self.saved or self.stats is None:
            return
        entry, rank = self.leaderboard.add(
            self.profile.name,
            self.stats["character"],
            self.score,
            self.stats["time_sec"],
            self.stats["max_combo"],
            email=self.profile.email,
        )
        self.saved = True
        self.saved_rank = rank
        self.saved_entry = entry

    def handle_event(self, event):
        if self.btn_retry.clicked(event):
            return "retry"
        if self.btn_menu.clicked(event):
            return "menu"
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_r:
                return "retry"
            if event.key == pygame.K_ESCAPE:
                return "menu"
        return None

    def draw(self, screen, mouse_pos):
        veil = pygame.Surface((W, H), pygame.SRCALPHA)
        veil.fill((10, 8, 22, 205))
        screen.blit(veil, (0, 0))

        draw_text(
            screen,
            "CHIẾN THẮNG!",
            self.fonts["big"],
            COLORS["gold"],
            (W // 2, 74),
            "center",
            outline=(45, 22, 0),
            ow=4,
        )
        draw_text(
            screen,
            "Nghê Vương - Hắc Ám đã bị khuất phục!",
            self.fonts["md"],
            (255, 240, 200),
            (W // 2, 122),
            "center",
        )

        # Panel trái: Kết quả & Lưu tên
        left = pygame.Rect(82, 162, 478, 376)
        draw_panel(screen, left, (26, 20, 46, 240), COLORS["gold"], bw=2, radius=16)
        draw_text(screen, "THÀNH TÍCH TRẬN ĐẤU", self.fonts["md"], COLORS["gold"], (left.centerx, left.top + 28), "center")

        if self.stats:
            rows = [
                ("Chiến binh", self.stats["character"], COLORS["cyan"]),
                ("Máu còn lại", "%d / %d HP" % (self.stats["hp_left"], self.stats["max_hp"]), COLORS["green"]),
                ("Thời gian hạ Boss", "%.1f giây" % self.stats["time_sec"], COLORS["text"]),
                ("Combo cao nhất", "x%d" % self.stats["max_combo"], COLORS["orange"]),
                ("Né vòng lửa", "%d lần" % self.stats["dodges"], COLORS["cyan"]),
            ]
            y = left.top + 62
            for k, v, col in rows:
                draw_text(screen, k, self.fonts["sm"], COLORS["muted"], (left.left + 26, y))
                draw_text(screen, v, self.fonts["sm"], col, (left.right - 26, y), "topright")
                y += 32

        draw_panel(screen, (left.left + 26, left.top + 224, left.w - 52, 46), (48, 36, 18, 230), COLORS["gold"], bw=2, radius=10)
        draw_text(screen, "TỔNG ĐIỂM:  %d" % self.score, self.fonts["md"], COLORS["gold"], (left.centerx, left.top + 247), "center")

        if self.saved and self.saved_entry:
            ok_box = pygame.Rect(110, 446, 422, 44)
            draw_panel(screen, ok_box, (22, 68, 44, 235), COLORS["green"], bw=2, radius=8)
            draw_text(
                screen,
                "Đã ghi danh %s — Hạng hiện tại: #%d" % (self.saved_entry["name"], self.saved_rank or 1),
                self.fonts["sm"],
                COLORS["green"],
                ok_box.center,
                "center",
            )

        # Panel phải: Bảng Xếp Hạng
        right = pygame.Rect(592, 162, 606, 458)
        draw_panel(screen, right, (22, 18, 42, 240), COLORS["cyan"], bw=2, radius=16)
        draw_text(screen, "BẢNG XẾP HẠNG CHIẾN BINH", self.fonts["md"], COLORS["gold"], (right.centerx, right.top + 28), "center")

        # Tiêu đề cột
        hdr_y = right.top + 60
        pygame.draw.line(screen, (80, 72, 118), (right.left + 20, hdr_y + 24), (right.right - 20, hdr_y + 24), 2)
        draw_text(screen, "HẠNG", self.fonts["xs"], COLORS["muted"], (right.left + 32, hdr_y))
        draw_text(screen, "NGƯỜI CHƠI", self.fonts["xs"], COLORS["muted"], (right.left + 100, hdr_y))
        draw_text(screen, "ĐIỂM", self.fonts["xs"], COLORS["muted"], (right.left + 355, hdr_y))
        draw_text(screen, "THỜI GIAN", self.fonts["xs"], COLORS["muted"], (right.left + 445, hdr_y))
        draw_text(screen, "COMBO", self.fonts["xs"], COLORS["muted"], (right.right - 34, hdr_y), "topright")

        y_row = hdr_y + 34
        for idx, entry in enumerate(self.leaderboard.top(8), start=1):
            is_me = self.saved_entry is entry
            row_r = pygame.Rect(right.left + 18, y_row - 4, right.w - 36, 38)
            if is_me:
                draw_panel(screen, row_r, (64, 50, 20, 235), COLORS["gold"], bw=2, radius=8)
            elif idx % 2 == 1:
                draw_panel(screen, row_r, (30, 24, 54, 180), None, bw=0, radius=6)
            rank_col = COLORS["gold"] if idx == 1 else ((215, 225, 240) if idx == 2 else ((220, 165, 110) if idx == 3 else COLORS["text"]))
            draw_text(screen, "#%d" % idx, self.fonts["sm"], rank_col, (right.left + 38, y_row + 6))
            draw_text(screen, str(entry["name"]), self.fonts["sm"], COLORS["gold"] if is_me else COLORS["text"], (right.left + 100, y_row + 6))
            draw_text(screen, "%d" % entry["score"], self.fonts["sm"], COLORS["green"], (right.left + 355, y_row + 6))
            draw_text(screen, "%.1fs" % entry["time_sec"], self.fonts["sm"], COLORS["cyan"], (right.left + 445, y_row + 6))
            draw_text(screen, "x%d" % entry["max_combo"], self.fonts["sm"], COLORS["orange"], (right.right - 34, y_row + 6), "topright")
            y_row += 44

        self.btn_retry.draw(screen, mouse_pos)
        self.btn_menu.draw(screen, mouse_pos)
