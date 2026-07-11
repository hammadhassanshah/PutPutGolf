import math
import os
import sys

from panda3d.core import (
    AmbientLight,
    ClockObject,
    DirectionalLight,
    Filename,
    LineSegs,
    NodePath,
    Point3,
    Quat,
    TextNode,
    Vec3,
    Vec4,
)
from direct.showbase.ShowBase import ShowBase
from direct.gui.OnscreenText import OnscreenText
from direct.interval.IntervalGlobal import LerpPosInterval, Sequence, Func

import geom_utils as geomutils

HERE = os.path.dirname(os.path.abspath(__file__))
GLB_DIR = os.path.join(HERE, "GolfAssets", "Models", "GLB format")
BAM_DIR = os.path.join(HERE, "assets_bam")

TILE = 4.0
COLS = 9
ROWS = 6
TILE_MODEL_SCALE = TILE
GRASS_Z = 0.063 * TILE

COURSE_HALF_X = COLS * TILE / 2.0
COURSE_HALF_Y = ROWS * TILE / 2.0
WALL_INNER_MARGIN = 0.55

WALL_HEIGHT = 1.4
WALL_THICK = 1.0

BALL_RADIUS = 0.5
BALL_Z = GRASS_Z + BALL_RADIUS
HOLE_RADIUS = 1.1


def tile_center(col, row, z=0.0):
    return Point3((col - (COLS - 1) / 2.0) * TILE,
                  (row - (ROWS - 1) / 2.0) * TILE, z)


BALL_START = tile_center(1, 2, BALL_Z)
HOLE_POS = tile_center(7, 3, 0.0)

FRICTION = 7.0
MAX_SPEED = 34.0
POWER_PER_UNIT = 1.5
STOP_SPEED = 0.6
MIN_SHOT_DRAG = 0.6
MAX_ARROW_LEN = 13.0

GREEN = Vec4(0.30, 0.62, 0.24, 1.0)
GREEN_DARK = Vec4(0.20, 0.45, 0.16, 1.0)
WALL_COLOR = Vec4(0.85, 0.55, 0.35, 1.0)
SKY = Vec4(0.32, 0.55, 0.85, 1.0)


class PuttPuttGolf(ShowBase):
    def __init__(self):
        ShowBase.__init__(self)

        self.disableMouse()
        self.setBackgroundColor(SKY)

        self.strokes = 0
        self.ball_vel = Vec3(0, 0, 0)
        self.state = "AIMING"
        self.aiming = False
        self.drag_start = None

        self.setup_lights()
        self.setup_course()
        self.setup_hole_and_flag()
        self.setup_ball()
        self.setup_camera()
        self.setup_arrow()
        self.setup_hud()
        self.setup_input()

        self.taskMgr.add(self.update, "update")

    def setup_lights(self):
        ambient = AmbientLight("ambient")
        ambient.setColor(Vec4(0.55, 0.55, 0.6, 1))
        self.render.setLight(self.render.attachNewNode(ambient))

        sun = DirectionalLight("sun")
        sun.setColor(Vec4(0.9, 0.9, 0.85, 1))
        sun_np = self.render.attachNewNode(sun)
        sun_np.setHpr(-40, -60, 0)
        self.render.setLight(sun_np)

    def place_tile(self, name, col, row, heading=0.0):
        model = self.load_asset(name)
        if model is None:
            return None
        holder = self.course.attachNewNode("tile")
        c = tile_center(col, row)
        holder.setPos(c.x, c.y, 0)
        holder.setH(heading)
        model.reparentTo(holder)
        model.setP(90)
        model.setScale(TILE_MODEL_SCALE)
        return model

    def setup_course(self):
        self.course = self.render.attachNewNode("course")
        self.build_proc_course()
        self.bound_x = COURSE_HALF_X - BALL_RADIUS
        self.bound_y = COURSE_HALF_Y - BALL_RADIUS

    def build_tile_course(self):
        for col in range(COLS):
            for row in range(ROWS):
                left = col == 0
                right = col == COLS - 1
                bottom = row == 0
                top = row == ROWS - 1

                if (left or right) and (top or bottom):
                    if right and bottom:
                        h = 0
                    elif right and top:
                        h = 90
                    elif left and top:
                        h = 180
                    else:
                        h = 270
                    name, head = "corner.bam", h
                elif right:
                    name, head = "side.bam", 0
                elif left:
                    name, head = "side.bam", 180
                elif top:
                    name, head = "side.bam", 90
                elif bottom:
                    name, head = "side.bam", 270
                else:
                    name, head = "open.bam", 0

                if self.place_tile(name, col, row, head) is None:
                    return False
        return True

    def build_proc_course(self):
        green = geomutils.make_plane(COURSE_HALF_X * 2, COURSE_HALF_Y * 2, "green", z=GRASS_Z)
        green.setColor(GREEN)
        green.reparentTo(self.course)

        span_x = COURSE_HALF_X * 2 + WALL_THICK * 2
        span_y = COURSE_HALF_Y * 2
        configs = [
            (span_x, WALL_THICK, 0, COURSE_HALF_Y + WALL_THICK / 2),
            (span_x, WALL_THICK, 0, -(COURSE_HALF_Y + WALL_THICK / 2)),
            (WALL_THICK, span_y, COURSE_HALF_X + WALL_THICK / 2, 0),
            (WALL_THICK, span_y, -(COURSE_HALF_X + WALL_THICK / 2), 0),
        ]
        for sx, sy, x, y in configs:
            wall = geomutils.make_box(sx, sy, WALL_HEIGHT, "wall")
            wall.setColor(WALL_COLOR)
            wall.setPos(x, y, WALL_HEIGHT / 2.0)
            wall.reparentTo(self.course)

    def setup_hole_and_flag(self):
        rim = geomutils.make_disc(HOLE_RADIUS + 0.18, "hole_rim", z=GRASS_Z + 0.015)
        rim.setColor(0.12, 0.22, 0.10, 1)
        rim.setPos(HOLE_POS.x, HOLE_POS.y, 0)
        rim.reparentTo(self.render)

        hole = geomutils.make_disc(HOLE_RADIUS, "hole", z=GRASS_Z + 0.02)
        hole.setColor(0.02, 0.02, 0.02, 1)
        hole.setPos(HOLE_POS.x, HOLE_POS.y, 0)
        hole.reparentTo(self.render)
        self.hole_np = hole

        self.build_proc_flag()

    def build_proc_flag(self):
        pole = geomutils.make_box(0.12, 0.12, 4.2, "pole")
        pole.setColor(0.95, 0.95, 0.95, 1)
        pole.setPos(HOLE_POS.x, HOLE_POS.y, GRASS_Z + 2.1)
        pole.reparentTo(self.render)
        flag = geomutils.make_box(0.05, 1.3, 0.9, "flag")
        flag.setColor(0.85, 0.18, 0.12, 1)
        flag.setPos(HOLE_POS.x, HOLE_POS.y + 0.65, GRASS_Z + 3.6)
        flag.reparentTo(self.render)

    def setup_ball(self):
        ball = self.load_asset("ball-red.bam")
        if ball is not None:
            ball.setScale(BALL_RADIUS / 0.035)
            self.ball_visual = ball
        else:
            ball = geomutils.make_sphere(BALL_RADIUS, "ball")
            ball.setColor(0.85, 0.25, 0.18, 1)
            self.ball_visual = ball

        self.ball = NodePath("ball_pivot")
        self.ball.reparentTo(self.render)
        self.ball.setPos(BALL_START)
        ball.reparentTo(self.ball)

    def setup_camera(self):
        self.camera.setPos(0, -44, 40)
        self.camera.lookAt(0, 2, 0)
        self.camLens.setFov(45)

    def setup_arrow(self):
        self.arrow_np = self.render.attachNewNode("arrow")
        self.arrow_np.hide()

    def setup_hud(self):
        self.stroke_text = OnscreenText(
            text="Shots: 0",
            pos=(0.06, -0.10),
            scale=0.08,
            fg=(1, 1, 1, 1),
            shadow=(0, 0, 0, 0.6),
            align=TextNode.ALeft,
            mayChange=True,
            parent=self.a2dTopLeft,
        )
        self.win_text = OnscreenText(
            text="",
            pos=(0, 0.15),
            scale=0.28,
            fg=(1, 1, 0.2, 1),
            shadow=(0, 0, 0, 0.7),
            align=TextNode.ACenter,
            mayChange=True,
        )
        self.win_sub = OnscreenText(
            text="",
            pos=(0, -0.12),
            scale=0.12,
            fg=(1, 1, 1, 1),
            shadow=(0, 0, 0, 0.7),
            align=TextNode.ACenter,
            mayChange=True,
        )

    def setup_input(self):
        self.accept("mouse1", self.on_mouse_down)
        self.accept("mouse1-up", self.on_mouse_up)
        self.accept("escape", sys.exit)
        self.accept("r", self.reset)

    def load_asset(self, filename):
        base = os.path.splitext(filename)[0]
        candidates = [
            os.path.join(BAM_DIR, base + ".bam"),
            os.path.join(GLB_DIR, base + ".glb"),
        ]
        for path in candidates:
            if not os.path.exists(path):
                continue
            try:
                model = self.loader.loadModel(Filename.fromOsSpecific(path), noCache=True)
                if model is not None:
                    return model
            except Exception:
                continue
        return None

    def ground_point(self):
        if not self.mouseWatcherNode.hasMouse():
            return None
        mpos = self.mouseWatcherNode.getMouse()
        near = Point3()
        far = Point3()
        self.camLens.extrude(mpos, near, far)
        near_w = self.render.getRelativePoint(self.cam, near)
        far_w = self.render.getRelativePoint(self.cam, far)
        dz = far_w.z - near_w.z
        if abs(dz) < 1e-6:
            return None
        t = (0.0 - near_w.z) / dz
        if t < 0:
            return None
        return near_w + (far_w - near_w) * t

    def on_mouse_down(self):
        if self.state != "AIMING":
            return
        gp = self.ground_point()
        if gp is None:
            return
        self.aiming = True
        self.drag_start = gp

    def on_mouse_up(self):
        if not self.aiming:
            return
        self.aiming = False
        self.arrow_np.hide()

        gp = self.ground_point()
        if gp is None or self.drag_start is None:
            return

        drag = gp - self.drag_start
        drag.z = 0
        dist = drag.length()
        if dist < MIN_SHOT_DRAG:
            return

        speed = min(dist * POWER_PER_UNIT, MAX_SPEED)
        direction = drag
        direction.normalize()
        self.ball_vel = direction * speed

        self.strokes += 1
        self.stroke_text.setText("Shots: %d" % self.strokes)
        self.state = "MOVING"

    def update_arrow(self):
        if not (self.aiming and self.state == "AIMING"):
            return
        gp = self.ground_point()
        if gp is None or self.drag_start is None:
            return
        drag = gp - self.drag_start
        drag.z = 0
        dist = drag.length()
        if dist < 1e-3:
            self.arrow_np.hide()
            return

        direction = Vec3(drag)
        direction.normalize()

        speed = min(dist * POWER_PER_UNIT, MAX_SPEED)
        length = (speed / MAX_SPEED) * MAX_ARROW_LEN
        if length < 0.5:
            length = 0.5

        start = self.ball.getPos()
        start.z = GRASS_Z + 0.06
        end = start + direction * length

        segs = LineSegs()
        segs.setThickness(4.0)
        segs.setColor(0.15, 0.15, 0.18, 1)
        segs.moveTo(start)
        segs.drawTo(end)

        left = Vec3(-direction.y, direction.x, 0)
        head = length * 0.22
        if head > 1.6:
            head = 1.6
        tip = end
        base_pt = end - direction * head
        segs.moveTo(tip)
        segs.drawTo(base_pt + left * head * 0.6)
        segs.moveTo(tip)
        segs.drawTo(base_pt - left * head * 0.6)

        self.arrow_np.removeNode()
        self.arrow_np = self.render.attachNewNode(segs.create())
        self.arrow_np.show()

    def update(self, task):
        dt = ClockObject.getGlobalClock().getDt()
        if dt > 0.05:
            dt = 0.05

        if self.state == "AIMING":
            self.update_arrow()
        elif self.state == "MOVING":
            self.step_ball(dt)

        return task.cont

    def step_ball(self, dt):
        pos = self.ball.getPos()
        vel = self.ball_vel

        speed = vel.length()
        if speed <= STOP_SPEED:
            self.ball_vel = Vec3(0, 0, 0)
            self.state = "AIMING"
            self.check_hole(pos)
            return

        pos += vel * dt

        new_speed = speed - FRICTION * dt
        if new_speed < 0:
            new_speed = 0
        self.ball_vel = vel * (new_speed / speed)

        if pos.x > self.bound_x:
            pos.x = self.bound_x
            self.ball_vel.x = -abs(self.ball_vel.x) * 0.85
        elif pos.x < -self.bound_x:
            pos.x = -self.bound_x
            self.ball_vel.x = abs(self.ball_vel.x) * 0.85
        if pos.y > self.bound_y:
            pos.y = self.bound_y
            self.ball_vel.y = -abs(self.ball_vel.y) * 0.85
        elif pos.y < -self.bound_y:
            pos.y = -self.bound_y
            self.ball_vel.y = abs(self.ball_vel.y) * 0.85

        pos.z = BALL_Z
        self.ball.setPos(pos)

        self.roll_ball(self.ball_vel, dt)

        if self.check_hole(pos):
            return

    def roll_ball(self, vel, dt):
        speed = vel.length()
        if speed < 1e-4:
            return
        axis = Vec3(vel.y, -vel.x, 0)
        axis.normalize()
        angle = (speed * dt) / BALL_RADIUS
        q = Quat()
        q.setFromAxisAngleRad(angle, axis)
        self.ball_visual.setQuat(self.ball_visual.getQuat() * q)

    def check_hole(self, pos):
        d = math.hypot(pos.x - HOLE_POS.x, pos.y - HOLE_POS.y)
        if d <= HOLE_RADIUS + BALL_RADIUS:
            self.sink_ball()
            return True
        return False

    def sink_ball(self):
        if self.state == "WON":
            return
        self.state = "WON"
        self.ball_vel = Vec3(0, 0, 0)
        self.aiming = False
        self.arrow_np.hide()

        target = Point3(HOLE_POS.x, HOLE_POS.y, GRASS_Z - BALL_RADIUS * 1.8)
        drop = Sequence(
            LerpPosInterval(self.ball, 0.35, target, blendType="easeIn"),
            Func(self.ball.hide),
            Func(self.show_win),
        )
        drop.start()

    def show_win(self):
        self.win_text.setText("YOU WIN")
        self.win_sub.setText("Final Score: %d strokes" % self.strokes)

    def reset(self):
        self.state = "AIMING"
        self.ball_vel = Vec3(0, 0, 0)
        self.strokes = 0
        self.aiming = False
        self.arrow_np.hide()
        self.ball.show()
        self.ball.setPos(BALL_START)
        self.ball_visual.setHpr(0, 0, 0)
        self.stroke_text.setText("Shots: 0")
        self.win_text.setText("")
        self.win_sub.setText("")


if __name__ == "__main__":
    game = PuttPuttGolf()
    game.run()
