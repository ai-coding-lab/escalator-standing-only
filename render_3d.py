"""render_3d.py — Blender 4.0 Cycles 3D Escalator Capacity Simulation (`escalator-standing-only`).

Generates:
- --mode preview : 3 keyframe stills (long wide, long closeup empty steps, short reversal) for instant visual QA
- --mode thumb   : High-res 1080x1920 hero frame (32 samples + OIDN) for thumbnail compositing
- --mode shot1   : 21.80s (654 frames @ 30fps) continuous camera shot of LONG escalators (Stand+Walk vs Both-Stand)
- --mode shot2   : 7.20s  (216 frames @ 30fps) SHORT escalator comparison showing reversal when walkers increase
"""

import argparse
import math
import os
import sys
from pathlib import Path
import bpy
from mathutils import Vector

# Parse CLI args after `--`
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument("--mode", choices=["preview", "preview_exit", "thumb", "shot0_exit", "shot1", "shot2"], default="preview")
ap.add_argument("--out", default="out")
ap.add_argument("--scale", type=int, default=55, help="Resolution percentage (55 => 594x1056, 100 => 1080x1920)")
ap.add_argument("--samples", type=int, default=4)
ap.add_argument("--fps", type=int, default=24)
ap.add_argument("--f-start", type=int, default=0)
ap.add_argument("--f-end", type=int, default=-1)
ap.add_argument("--no-encode", action="store_true")
args = ap.parse_args(argv)

OUT_DIR = Path(args.out)
OUT_DIR.mkdir(parents=True, exist_ok=True)
FPS = args.fps


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE"
    sc.eevee.taa_render_samples = args.samples
    sc.eevee.use_bloom = True
    sc.eevee.bloom_threshold = 1.1
    sc.eevee.bloom_intensity = 0.08
    sc.eevee.bloom_radius = 4.5
    sc.eevee.use_gtao = False

    sc.render.resolution_x = 1080
    sc.render.resolution_y = 1920
    sc.render.resolution_percentage = args.scale
    sc.render.fps = FPS
    sc.render.image_settings.file_format = "PNG"

    sc.view_settings.view_transform = "AgX"
    try:
        sc.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        pass
    sc.view_settings.exposure = 0.20

    world = bpy.data.worlds.new("StudioWorld")
    sc.world = world
    world.use_nodes = True
    nt = world.node_tree
    bg = nt.nodes.get("Background")
    bg.inputs[0].default_value = (0.016, 0.028, 0.052, 1.0)
    bg.inputs[1].default_value = 0.85
    return sc


def make_mat(name, color, roughness=0.45, metallic=0.0, emission=None, emit_strength=0.0, alpha=1.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if emission is not None and emit_strength > 0:
        bsdf.inputs["Emission Color"].default_value = (*emission, 1.0)
        bsdf.inputs["Emission Strength"].default_value = emit_strength
    if alpha < 1.0:
        bsdf.inputs["Alpha"].default_value = alpha
        m.blend_method = "BLEND"
    return m


def add_box(name, loc, size, mat, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc, rotation=rot)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = size
    obj.data.materials.append(mat)
    return obj


def add_person_mesh(name, mat_body, mat_head):
    """Build a crisp stylized commuter figure (capsule torso + sphere head + base ring)."""
    # Body cylinder/capsule
    bpy.ops.mesh.primitive_cylinder_add(vertices=14, radius=0.17, depth=0.82, location=(0, 0, 0.45))
    body = bpy.context.active_object
    body.data.materials.append(mat_body)

    # Head sphere
    bpy.ops.mesh.primitive_uv_sphere_add(segments=14, ring_count=10, radius=0.145, location=(0, 0, 1.03))
    head = bpy.context.active_object
    head.data.materials.append(mat_head)

    # Join into single clean object with origin at feet (0, 0, 0)
    bpy.ops.object.select_all(action="DESELECT")
    body.select_set(True)
    head.select_set(True)
    bpy.context.view_layer.objects.active = body
    bpy.ops.object.join()
    body.name = name
    # Set origin to world (0,0,0)
    bpy.context.scene.cursor.location = (0, 0, 0)
    bpy.ops.object.origin_set(type="ORIGIN_CURSOR")
    return body


def setup_lighting():
    # Key warm-white directional light from upper front-left
    ld = bpy.data.lights.new("KeyLight", type="AREA")
    ld.energy = 1800
    ld.size = 8.0
    ld.color = (1.0, 0.96, 0.90)
    lo = bpy.data.objects.new("KeyLight", ld)
    lo.location = (-7.0, -9.0, 14.0)
    lo.rotation_euler = (math.radians(48), 0, math.radians(-32))
    bpy.context.collection.objects.link(lo)

    # Cool rim light from upper back-right
    rd = bpy.data.lights.new("RimLight", type="AREA")
    rd.energy = 1100
    rd.size = 7.0
    rd.color = (0.55, 0.80, 1.0)
    ro = bpy.data.objects.new("RimLight", rd)
    ro.location = (8.0, 14.0, 12.0)
    ro.rotation_euler = (math.radians(-42), 0, math.radians(150))
    bpy.context.collection.objects.link(ro)

    # Soft front fill
    fd = bpy.data.lights.new("FillLight", type="AREA")
    fd.energy = 450
    fd.size = 10.0
    fd.color = (0.72, 0.86, 1.0)
    fo = bpy.data.objects.new("FillLight", fd)
    fo.location = (0.0, -11.0, 6.0)
    fo.rotation_euler = (math.radians(72), 0, 0)
    bpy.context.collection.objects.link(fo)


def build_escalator_scene(is_short: bool = False, exit_hook: bool = False):
    sc = reset_scene()
    setup_lighting()

    # Materials
    m_floor = make_mat("Floor", (0.045, 0.065, 0.105), roughness=0.55, metallic=0.15)
    m_deck = make_mat("Deck", (0.065, 0.095, 0.145), roughness=0.42, metallic=0.25)
    m_step = make_mat("Step", (0.14, 0.18, 0.25), roughness=0.38, metallic=0.65)
    m_yellow = make_mat("YellowEdge", (1.0, 0.78, 0.16), roughness=0.35, emission=(1.0, 0.78, 0.16), emit_strength=0.9)
    m_wall = make_mat("Wall", (0.10, 0.14, 0.21), roughness=0.32, metallic=0.55)
    m_glass = make_mat("Glass", (0.28, 0.48, 0.68), roughness=0.12, metallic=0.0, alpha=0.28)

    m_rail_l = make_mat("RailLeft", (1.0, 0.42, 0.32), roughness=0.25, emission=(1.0, 0.36, 0.26), emit_strength=2.2)
    m_rail_r = make_mat("RailRight", (0.20, 0.92, 0.68), roughness=0.25, emission=(0.18, 0.90, 0.64), emit_strength=2.2)

    m_head = make_mat("Head", (0.94, 0.96, 1.0), roughness=0.35, emission=(0.85, 0.90, 1.0), emit_strength=0.18)
    m_stand_l = make_mat("StandLeft", (0.98, 0.56, 0.22), roughness=0.35, emission=(0.98, 0.48, 0.15), emit_strength=0.45)
    m_walk_l = make_mat("WalkLeft", (0.24, 0.84, 1.0), roughness=0.30, emission=(0.20, 0.80, 1.0), emit_strength=0.95)
    m_stand_r1 = make_mat("StandRight1", (0.18, 0.90, 0.62), roughness=0.32, emission=(0.14, 0.85, 0.56), emit_strength=0.55)
    m_stand_r2 = make_mat("StandRight2", (0.24, 0.78, 0.92), roughness=0.32, emission=(0.18, 0.72, 0.88), emit_strength=0.50)

    m_empty_hl = make_mat("EmptyHL", (1.0, 0.22, 0.22), roughness=0.2, emission=(1.0, 0.18, 0.18), emit_strength=3.2)
    m_full_hl = make_mat("FullHL", (0.18, 0.96, 0.66), roughness=0.2, emission=(0.18, 0.96, 0.66), emit_strength=2.4)

    # Geometry parameters
    n_steps = 11 if is_short else 26
    step_dy = 0.52
    step_dz = 0.28
    esc_len_y = n_steps * step_dy
    esc_h_z = n_steps * step_dz
    esc_w = 1.48
    x_left = -1.32
    x_right = 1.32
    slope_ang = math.atan2(step_dz, step_dy)
    slope_len = math.hypot(esc_len_y, esc_h_z)

    # Lower station concourse floor & upper landing platform
    add_box("LowerFloor", (0, -3.5, -0.15), (14.0, 11.0, 0.30), m_floor)
    add_box("UpperDeck", (0, esc_len_y + 2.8, esc_h_z - 0.15), (14.0, 7.0, 0.30), m_deck)
    # Subtle center divider strip on lower floor
    add_box("CenterLine", (0, -2.6, 0.01), (0.06, 6.2, 0.02), m_wall)

    # Build static escalator housings (Left and Right)
    for tag, cx, m_rail in [("L", x_left, m_rail_l), ("R", x_right, m_rail_r)]:
        # Side skirt walls & handrails
        for side in (-1, 1):
            sx = cx + side * (esc_w / 2.0 + 0.08)
            # Lower base truss along slope
            add_box(
                f"Truss_{tag}_{side}",
                (sx, esc_len_y / 2.0, esc_h_z / 2.0 - 0.10),
                (0.16, slope_len + 0.6, 0.55),
                m_wall,
                rot=(slope_ang, 0, 0),
            )
            # Translucent glass balustrade
            add_box(
                f"Glass_{tag}_{side}",
                (sx, esc_len_y / 2.0, esc_h_z / 2.0 + 0.52),
                (0.05, slope_len + 0.3, 0.72),
                m_glass,
                rot=(slope_ang, 0, 0),
            )
            # Glowing top handrail
            add_box(
                f"Rail_{tag}_{side}",
                (sx, esc_len_y / 2.0, esc_h_z / 2.0 + 0.90),
                (0.11, slope_len + 0.4, 0.09),
                m_rail,
                rot=(slope_ang, 0, 0),
            )
        # Entry & exit comb plates
        add_box(f"EntryPlate_{tag}", (cx, -0.35, 0.02), (esc_w + 0.25, 0.70, 0.05), m_wall)
        add_box(f"ExitPlate_{tag}", (cx, esc_len_y + 0.35, esc_h_z + 0.02), (esc_w + 0.25, 0.70, 0.05), m_wall)

    # Moving steps (animated via Python frame handler or direct per-frame update)
    step_objs = {"L": [], "R": []}
    for tag, cx in [("L", x_left), ("R", x_right)]:
        for i in range(n_steps + 1):
            # Step tread + bright yellow safety lip joined as one mesh
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, -0.10))
            tread = bpy.context.active_object
            tread.scale = (esc_w - 0.04, step_dy - 0.02, 0.20)
            tread.data.materials.append(m_step)

            bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, -step_dy * 0.44, 0.005))
            lip = bpy.context.active_object
            lip.scale = (esc_w - 0.06, 0.055, 0.015)
            lip.data.materials.append(m_yellow)

            bpy.ops.object.select_all(action="DESELECT")
            tread.select_set(True)
            lip.select_set(True)
            bpy.context.view_layer.objects.active = tread
            bpy.ops.object.join()
            tread.name = f"Step_{tag}_{i}"
            bpy.context.scene.cursor.location = (0, 0, 0)
            bpy.ops.object.origin_set(type="ORIGIN_CURSOR")
            step_objs[tag].append(tread)

    # Highlight pads for Beat 3 (red empty walking steps on Left) & Beat 4 (emerald full steps on Right)
    empty_pads = []
    full_pads = []
    if not is_short:
        for i in range(n_steps):
            ep = add_box(f"EmptyPad_{i}", (x_left - 0.36, 0, -50), (0.62, step_dy * 0.78, 0.03), m_empty_hl)
            empty_pads.append(ep)
            fp = add_box(f"FullPad_{i}", (x_right, 0, -50), (esc_w - 0.14, step_dy * 0.78, 0.03), m_full_hl)
            full_pads.append(fp)

    # Create passenger pools
    # Left escalator: right lane = standers (1 per step), left lane = walkers (sparse on long, dense on short!)
    # Right escalator: BOTH lanes = standers (2 per step!)
    n_stand_l = n_steps + 2
    n_walk_l = 10 if is_short else 7
    n_stand_r = (n_steps + 2) * 2

    stand_l_objs = [add_person_mesh(f"SL_{i}", m_stand_l, m_head) for i in range(n_stand_l)]
    walk_l_objs = [add_person_mesh(f"WL_{i}", m_walk_l, m_head) for i in range(n_walk_l)]
    stand_r_objs = [
        add_person_mesh(f"SR_{i}", m_stand_r1 if i % 2 == 0 else m_stand_r2, m_head)
        for i in range(n_stand_r)
    ]

    # Bottom entrance queues (visual proof of congestion difference!)
    # Long mode: Left has a LONG backed-up queue (16 people), Right has a SHORT smooth queue (5 people)
    # Short mode: Left clears briskly (5 people), Right builds a slight queue (11 people)
    n_q_l = 5 if is_short else 16
    n_q_r = 11 if is_short else 5
    q_l_objs = [add_person_mesh(f"QL_{i}", m_stand_l if i % 4 != 0 else m_walk_l, m_head) for i in range(n_q_l)]
    q_r_objs = [add_person_mesh(f"QR_{i}", m_stand_r1 if i % 2 == 0 else m_stand_r2, m_head) for i in range(n_q_r)]

    # Camera + Track-To target empty
    cam_data = bpy.data.cameras.new("MainCam")
    cam_data.lens = 42.0
    cam_obj = bpy.data.objects.new("MainCam", cam_data)
    bpy.context.collection.objects.link(cam_obj)
    sc.camera = cam_obj

    target = bpy.data.objects.new("CamTarget", None)
    bpy.context.collection.objects.link(target)
    tc = cam_obj.constraints.new("TRACK_TO")
    tc.target = target
    tc.track_axis = "TRACK_NEGATIVE_Z"
    tc.up_axis = "UP_Y"

    def smoothstep(a, b, x):
        t = max(0.0, min(1.0, (x - a) / max(1e-6, b - a)))
        return t * t * (3.0 - 2.0 * t)

    def lerp(a, b, t):
        return a + (b - a) * t

    def update_at_time(t: float):
        # Step speed: 2.0 steps/sec
        step_speed = 2.0
        phase = (t * step_speed) % 1.0

        # 1. Position steps
        for tag, cx in [("L", x_left), ("R", x_right)]:
            for i, sobj in enumerate(step_objs[tag]):
                u = (i + phase) / n_steps
                if u > 1.02:
                    u -= (n_steps + 1) / n_steps
                y = u * esc_len_y
                z = max(0.0, min(esc_h_z, u * esc_h_z))
                sobj.location = (cx, y, z)

        # 2. Left Escalator — Standing lane (right half: x_left + 0.35)
        exit_extra_steps = 5.5 if exit_hook else 1.5
        for i, obj in enumerate(stand_l_objs):
            s_idx = (i * 1.15 + t * step_speed) % (n_steps + exit_extra_steps)
            u = s_idx / n_steps
            if u <= 1.0:
                obj.location = (x_left + 0.35, u * esc_len_y, max(0.0, min(esc_h_z, u * esc_h_z)))
            else:
                extra = (u - 1.0) * esc_len_y
                obj.location = (x_left + 0.35, esc_len_y + extra, esc_h_z)

        # 3. Left Escalator — Walking lane (left half: x_left - 0.35)
        walk_speed = 3.55 if is_short else 3.45
        walk_spacing = 2.2 if is_short else 5.4
        walker_positions_u = []
        cycle_len = n_walk_l * walk_spacing
        # In exit_hook mode, offset phase so a bright cyan walker zooms off the top exit right at t=0.2..1.8s!
        t_walk_off = 5.6 if exit_hook else 0.0
        for i, obj in enumerate(walk_l_objs):
            s_idx = (i * walk_spacing + (t + t_walk_off) * walk_speed) % cycle_len
            if s_idx <= n_steps + exit_extra_steps:
                u = s_idx / n_steps
                bob = 0.045 * abs(math.sin(t * 9.5 + i * 1.7))
                if u <= 1.0:
                    obj.location = (x_left - 0.35, u * esc_len_y, u * esc_h_z + bob)
                    walker_positions_u.append(u)
                else:
                    extra = (u - 1.0) * esc_len_y
                    obj.location = (x_left - 0.35, esc_len_y + extra, esc_h_z + bob)
            else:
                obj.location = (x_left - 0.35, -30, -30)

        # 4. Right Escalator — BOTH lanes standing (2 people side-by-side per ~1.15 steps!)
        for i, obj in enumerate(stand_r_objs):
            row = i // 2
            lane = -1 if (i % 2 == 0) else 1
            s_idx = (row * 1.15 + (0.25 if lane == 1 else 0.0) + t * step_speed) % (n_steps + exit_extra_steps)
            u = s_idx / n_steps
            lx = x_right + lane * 0.35
            if u <= 1.0:
                obj.location = (lx, u * esc_len_y, max(0.0, min(esc_h_z, u * esc_h_z)))
            else:
                extra = (u - 1.0) * esc_len_y
                obj.location = (lx, esc_len_y + extra, esc_h_z)

        # 5. Bottom entrance queues (subtle shuffling motion)
        for i, obj in enumerate(q_l_objs):
            row = i // 2
            col = i % 2
            jitter = 0.08 * math.sin(t * 2.4 + i * 1.1)
            qx = x_left + (col - 0.5) * 0.58 + 0.06 * math.sin(i * 2.3)
            qy = -0.85 - row * 0.52 + jitter
            obj.location = (qx, qy, 0.0)

        for i, obj in enumerate(q_r_objs):
            row = i // 2
            col = i % 2
            jitter = 0.08 * math.sin(t * 2.6 + i * 1.3)
            qx = x_right + (col - 0.5) * 0.58 + 0.06 * math.cos(i * 1.9)
            qy = -0.85 - row * 0.52 + jitter
            obj.location = (qx, qy, 0.0)

        # 6. Beat 3 & Beat 4 glowing step highlights (long shot only, disabled in exit_hook)
        if not is_short and not exit_hook:
            hl_empty_on = smoothstep(12.2, 12.8, t) * (1.0 - smoothstep(17.1, 17.6, t))
            hl_full_on = smoothstep(17.2, 17.8, t) * (1.0 - smoothstep(21.5, 22.0, t))
            pulse = 0.72 + 0.28 * math.sin(t * 8.0)

            for i, ep in enumerate(empty_pads):
                u = (i + phase) / n_steps
                if hl_empty_on > 0.05 and 0.06 <= u <= 0.94:
                    near_walker = any(abs(wu - u) < 0.075 for wu in walker_positions_u)
                    if not near_walker:
                        ep.location = (x_left - 0.35, u * esc_len_y, u * esc_h_z + 0.045)
                        ep.scale = (0.60 * pulse, step_dy * 0.76, 0.03)
                    else:
                        ep.location = (x_left - 0.35, 0, -50)
                else:
                    ep.location = (x_left - 0.35, 0, -50)

            for i, fp in enumerate(full_pads):
                u = (i + phase) / n_steps
                if hl_full_on > 0.05 and 0.06 <= u <= 0.94:
                    fp.location = (x_right, u * esc_len_y, u * esc_h_z + 0.045)
                    fp.scale = ((esc_w - 0.14), step_dy * 0.76, 0.03)
                else:
                    fp.location = (x_right, 0, -50)

        # 7. Camera choreography
        if exit_hook:
            # Diagonal close-up right at the TOP EXIT (similar to the 13s oblique angle!)
            # Shows Left fast cyan walker stepping off first while Right pours out two-by-two nonstop!
            p = smoothstep(0.0, 3.80, t)
            cam_obj.location = (lerp(-4.5, -3.5, p), lerp(5.8, 6.6, p), lerp(12.2, 11.9, p))
            target.location = (0.15, esc_len_y - 0.4, esc_h_z + 0.4)
        elif is_short:
            p = smoothstep(0.0, 7.2, t)
            cam_obj.location = (lerp(-0.45, 0.45, p), lerp(-8.8, -8.2, p), lerp(8.8, 8.2, p))
            target.location = (0.0, esc_len_y * 0.48, esc_h_z * 0.58)
        else:
            c_wide = Vector((0.0, -12.6, 14.2))
            t_wide = Vector((0.0, 5.2, 4.0))

            c_left = Vector((-4.1, -5.2, 9.2))
            t_left = Vector((x_left - 0.15, 6.2, 3.8))

            c_right = Vector((3.5, -6.2, 10.2))
            t_right = Vector((x_right * 0.45, 5.4, 3.6))

            if t < 12.2:
                p = t / 12.2
                cam_obj.location = (lerp(-0.55, 0.55, p), lerp(-12.8, -12.2, p), lerp(14.4, 13.8, p))
                target.location = t_wide
            elif t < 17.2:
                w = smoothstep(12.2, 13.4, t)
                cam_obj.location = c_wide.lerp(c_left, w)
                target.location = t_wide.lerp(t_left, w)
            else:
                w = smoothstep(17.2, 18.4, t)
                cam_obj.location = c_left.lerp(c_right, w)
                target.location = t_left.lerp(t_right, w)

    return sc, update_at_time


def render_frames_to_mp4(sc, update_fn, dur: float, tag: str, out_mp4: Path):
    import subprocess as sp
    fdir = OUT_DIR / f"frames_{tag}"
    fdir.mkdir(parents=True, exist_ok=True)
    n_frames = int(round(dur * FPS))
    f0 = max(0, args.f_start)
    f1 = n_frames if args.f_end < 0 else min(n_frames, args.f_end)
    for f in range(f0, f1):
        fp = fdir / f"frame_{f:04d}.png"
        if fp.exists() and fp.stat().st_size > 10000:
            continue
        t = f / FPS
        update_fn(t)
        sc.render.filepath = str(fp)
        bpy.ops.render.render(write_still=True)
        if f % 40 == 0 or f == f1 - 1:
            print(f"[{tag}] rendered frame {f + 1}/{n_frames} (t={t:.2f}s)", flush=True)

    if not args.no_encode:
        sp.run([
            "ffmpeg", "-y", "-loglevel", "error",
            "-framerate", str(FPS),
            "-i", str(fdir / "frame_%04d.png"),
            "-vf", "scale=1080:1920:flags=lanczos,fps=30",
            "-c:v", "libx264", "-preset", "medium", "-crf", "16",
            "-pix_fmt", "yuv420p", str(out_mp4),
        ], check=True)
        print(f"Saved {out_mp4}", flush=True)


if args.mode == "preview":
    sc, upd = build_escalator_scene(is_short=False)
    for name, t in [("preview_long_wide.png", 2.0), ("preview_long_empty.png", 14.5), ("preview_long_full.png", 19.5)]:
        upd(t)
        sc.render.filepath = str(OUT_DIR / name)
        bpy.ops.render.render(write_still=True)
    sc2, upd2 = build_escalator_scene(is_short=True)
    upd2(3.0)
    sc2.render.filepath = str(OUT_DIR / "preview_short_rev.png")
    bpy.ops.render.render(write_still=True)
    print("Preview stills done.")

elif args.mode == "preview_exit":
    sc, upd = build_escalator_scene(is_short=False, exit_hook=True)
    for name, t in [("preview_exit_00.png", 0.3), ("preview_exit_15.png", 1.5), ("preview_exit_30.png", 3.0)]:
        upd(t)
        sc.render.filepath = str(OUT_DIR / name)
        bpy.ops.render.render(write_still=True)
    print("Exit preview stills done.")

elif args.mode == "shot0_exit":
    sc, upd = build_escalator_scene(is_short=False, exit_hook=True)
    render_frames_to_mp4(sc, upd, 3.80, "shot0_exit", OUT_DIR / "shot0_exit_hook.mp4")

elif args.mode == "thumb":
    sc, upd = build_escalator_scene(is_short=False)
    sc.render.resolution_percentage = 100
    sc.eevee.taa_render_samples = 32
    upd(3.5)
    sc.render.filepath = str(OUT_DIR / "thumb_3d_hero.png")
    bpy.ops.render.render(write_still=True)
    print("Saved out/thumb_3d_hero.png")

elif args.mode == "shot1":
    sc, upd = build_escalator_scene(is_short=False)
    render_frames_to_mp4(sc, upd, 21.80, "shot1", OUT_DIR / "shot1_long_escalator.mp4")

elif args.mode == "shot2":
    sc, upd = build_escalator_scene(is_short=True)
    render_frames_to_mp4(sc, upd, 7.20, "shot2", OUT_DIR / "shot2_short_escalator.mp4")
