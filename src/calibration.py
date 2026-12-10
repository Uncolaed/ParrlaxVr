"""Map OpenCV camera coordinates to the physical monitor coordinate frame."""

from dataclasses import dataclass

from .projection import Eye


@dataclass
class Calibration:
    # Camera optical center relative to screen center; webcam above monitor => y > 0.
    camera_x_m: float
    camera_y_m: float
    camera_z_m: float
    screen_width_m: float
    screen_height_m: float
    nominal_eye_distance_m: float
    neutral_x_m: float = 0.0
    neutral_y_m: float = 0.0
    neutral_z_m: float = 0.0

    def from_camera(self, eye_xyz_m) -> Eye:
        x, y, z = eye_xyz_m
        return Eye(self.camera_x_m + x - self.neutral_x_m,
                   self.camera_y_m + y + self.neutral_y_m,
                   self.camera_z_m + z - self.neutral_z_m)

    def center_on(self, eye_xyz_m) -> None:
        """Use current pose as screen center at nominal distance."""
        x, y, z = eye_xyz_m
        self.neutral_x_m = self.camera_x_m + x
        self.neutral_y_m = -y - self.camera_y_m
        self.neutral_z_m = self.camera_z_m + z - self.nominal_eye_distance_m

    def center_on_mapped(self, eye) -> None:
        """Center an already mapped eye and adopt its distance as nominal.

        Offsets are applied incrementally, so this also works after a manual
        recenter and does not depend on the camera's installed position.
        """
        nominal = min(1.0, max(.3, eye.z))
        self.neutral_x_m += eye.x
        self.neutral_y_m -= eye.y
        self.neutral_z_m += eye.z - nominal
        self.nominal_eye_distance_m = nominal
