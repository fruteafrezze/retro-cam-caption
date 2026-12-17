import time
from PIL import Image, ImageDraw, ImageFont
from luma.core.interface.serial import i2c
from luma.oled.device import ssd1306  # ganti ke sh1106 jika layar 1.3" SH1106

from config import (
    OLED_CAPTION_HEIGHT,
    OLED_HEIGHT,
    OLED_I2C_ADDR,
    OLED_I2C_PORT,
    OLED_WIDTH,
)


class OledUI:
    def __init__(self, port: int = OLED_I2C_PORT, address: int = OLED_I2C_ADDR):
        serial = i2c(port=port, address=address)
        self.device = ssd1306(serial)
        self.width = self.device.width or OLED_WIDTH
        self.height = self.device.height or OLED_HEIGHT
        self.font = ImageFont.load_default()

    def clear(self):
        self.device.clear()

    def show_message(self, line1: str, line2: str = "", line3: str = ""):
        img = Image.new("1", (self.width, self.height), 0)
        draw = ImageDraw.Draw(img)
        if line1:
            draw.text((4, 8), line1[:21], fill=1, font=self.font)
        if line2:
            draw.text((4, 24), line2[:21], fill=1, font=self.font)
        if line3:
            draw.text((4, 40), line3[:21], fill=1, font=self.font)
        self.device.display(img)

    def show_countdown(self, seconds: int, header: str = "Siap-siap pose!"):
        for sisa in range(seconds, 0, -1):
            img = Image.new("1", (self.width, self.height), 0)
            draw = ImageDraw.Draw(img)
            draw.text((8, 12), header[:20], fill=1, font=self.font)
            draw.text((58, 34), str(sisa), fill=1, font=self.font)
            self.device.display(img)
            time.sleep(1)

    def show_photo_with_caption(self, frame_rgb, caption: str, prefix: str = ""):
        caption_h = min(OLED_CAPTION_HEIGHT, self.height // 3)
        photo_h = self.height - caption_h

        photo_1bit = (
            Image.fromarray(frame_rgb)
            .resize((self.width, photo_h))
            .convert("1")
        )

        canvas = Image.new("1", (self.width, self.height), 0)
        canvas.paste(photo_1bit, (0, 0))

        draw = ImageDraw.Draw(canvas)
        draw.rectangle((0, photo_h, self.width, self.height), fill=0)
        teks = f"{prefix} {caption}".strip() if prefix else caption
        draw.text((3, photo_h + 2), teks[:22], fill=1, font=self.font)
        self.device.display(canvas)