from dataclasses import dataclass

import numpy as np


@dataclass
class Viewport:
    width: int = 1
    height: int = 1
    raster_w: int = 1
    raster_h: int = 1
    zoom: float = 1.0
    offset_x: float = 0.0
    offset_y: float = 0.0
    fitted: bool = True

    def resize(self, width, height):
        old_width, old_height = self.width, self.height
        self.width, self.height = max(1, width), max(1, height)
        if self.fitted:
            self.fit()
        else:
            self.offset_x += (self.width - old_width) / 2
            self.offset_y += (self.height - old_height) / 2

    def set_raster(self, width, height):
        self.raster_w, self.raster_h = width, height
        self.fit()

    def fit(self):
        padding = min(58, self.width * 0.16, self.height * 0.16)
        self.zoom = min(
            (self.width - padding) / self.raster_w, (self.height - padding) / self.raster_h, 2.0
        )
        self.offset_x = (self.width - self.raster_w * self.zoom) / 2
        self.offset_y = (self.height - self.raster_h * self.zoom) / 2
        self.fitted = True

    @property
    def matrix(self):
        return np.array(
            [
                [self.zoom, 0, self.offset_x + self.zoom / 2],
                [0, self.zoom, self.offset_y + self.zoom / 2],
                [0, 0, 1],
            ],
            dtype=np.float64,
        )

    def zoom_at(self, factor, x=None, y=None):
        x = self.width / 2 if x is None else x
        y = self.height / 2 if y is None else y
        new_zoom = min(24.0, max(min(0.015, self.zoom), self.zoom * factor))
        ratio = new_zoom / self.zoom
        self.offset_x = x + (self.offset_x - x) * ratio
        self.offset_y = y + (self.offset_y - y) * ratio
        self.zoom = new_zoom
        self.fitted = False

    def pan(self, dx, dy):
        self.offset_x += dx
        self.offset_y += dy
        self.fitted = False
