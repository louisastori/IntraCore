#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn maps_the_corners_and_clamps_coordinates_outside_the_building() {
        let frame = Rect::from_min_size(Pos2::new(4.0, 5.0), Vec2::new(240.0, 180.0));
        let projection = PlanProjection::new(frame, 40.0, 20.0).unwrap();
        let origin = projection.screen([0.0, 0.0]);
        let upper_right = projection.screen([40.0, 20.0]);
        assert_eq!(projection.metric(origin), [0.0, 0.0]);
        assert_eq!(projection.metric(upper_right), [40.0, 20.0]);
        assert_eq!(projection.metric(Pos2::new(-500.0, -500.0)), [0.0, 20.0]);
        assert_eq!(
            projection.metric(projection.screen([12.0, 8.0])),
            [12.0, 8.0]
        );
    }
}
use eframe::egui::{Pos2, Rect, Vec2};

#[derive(Clone, Copy)]
pub struct PlanProjection {
    pub bounds: Rect,
    pub length_m: f64,
    pub width_m: f64,
}

impl PlanProjection {
    pub fn new(space: Rect, length_m: f64, width_m: f64) -> Option<Self> {
        let scale = (f64::from(space.width()) / length_m).min(f64::from(space.height()) / width_m);
        let size = Vec2::new((length_m * scale) as f32, (width_m * scale) as f32);
        if !size.is_finite() || size.x <= 0.0 || size.y <= 0.0 {
            return None;
        }
        Some(Self {
            bounds: Rect::from_center_size(space.center(), size),
            length_m,
            width_m,
        })
    }

    pub fn screen(self, [x, y]: [f64; 2]) -> Pos2 {
        Pos2::new(
            self.bounds.left() + self.bounds.width() * (x / self.length_m) as f32,
            self.bounds.bottom() - self.bounds.height() * (y / self.width_m) as f32,
        )
    }

    pub fn metric(self, position: Pos2) -> [f64; 2] {
        let x = f64::from(position.x - self.bounds.left()) / f64::from(self.bounds.width());
        let y = f64::from(self.bounds.bottom() - position.y) / f64::from(self.bounds.height());
        [
            x.clamp(0.0, 1.0) * self.length_m,
            y.clamp(0.0, 1.0) * self.width_m,
        ]
    }

    pub fn rectangle(self, x: f64, y: f64, length: f64, width: f64) -> Rect {
        Rect::from_min_max(self.screen([x, y + width]), self.screen([x + length, y]))
    }
}
