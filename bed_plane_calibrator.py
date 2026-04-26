# bed_plane_calibrator.py
# Smart bed leveling helper using least-squares plane fit.
# Tells the user which bed screw to turn, which direction, and how much.
#
# Tested target: Creality K2 Pro (probe = prtouch_v3), Klipper / CrealityOS.
# Place this file at: /usr/share/klipper/klippy/extras/bed_plane_calibrator.py
# Then add [bed_plane_calibrator] section to your printer config.

import math
import logging
import itertools


THREAD_PITCHES = {
    'CW-M3':  0.5,  'CCW-M3': 0.5,
    'CW-M4':  0.7,  'CCW-M4': 0.7,
    'CW-M5':  0.8,  'CCW-M5': 0.8,
}

# Probe object names to try when autodetecting (priority order).
PROBE_AUTODETECT = (
    'prtouch_v3', 'prtouch_v2', 'prtouch',
    'probe', 'bltouch', 'smart_effector',
)


class _Screw(object):
    __slots__ = ('x', 'y', 'name')

    def __init__(self, x, y, name):
        self.x = float(x)
        self.y = float(y)
        self.name = name


class BedPlaneCalibrator(object):
    def __init__(self, config):
        self.printer = config.get_printer()
        self.gcode = self.printer.lookup_object('gcode')

        # ---- Required ----
        self.screws = self._load_screws(config)

        # ---- Optional with defaults ----
        # NB: config.getchoice() returns the dict VALUE, not the key.
        # We need both the name (for CW/CCW direction) and the pitch (mm).
        thread_name = config.get('screw_thread', 'CW-M4').upper()
        if thread_name not in THREAD_PITCHES:
            raise config.error(
                "bed_plane_calibrator: screw_thread must be one of: %s "
                "(got %r)" % (", ".join(sorted(THREAD_PITCHES)), thread_name)
            )
        self.thread_name = thread_name
        self.pitch = THREAD_PITCHES[thread_name]

        view = config.get('screw_view', 'BOTTOM').upper()
        if view not in ('TOP', 'BOTTOM'):
            raise config.error(
                "bed_plane_calibrator: screw_view must be TOP or BOTTOM"
            )
        self.view = view

        self.horizontal_move_z = config.getfloat(
            'horizontal_move_z', 10.0, above=0.
        )
        self.travel_speed = config.getfloat(
            'travel_speed', 100.0, above=0.
        )
        self.tolerance = config.getfloat(
            'tolerance', 0.01, above=0.
        )
        # Optional explicit probe section name; otherwise autodetect.
        self.probe_name = config.get('probe_name', None)

        # ---- Runtime state ----
        self.steps = []
        self._probe_obj = None

        # Defer probe binding — at __init__ time the probe section
        # ([prtouch_v3], etc.) may not be loaded yet.
        self.printer.register_event_handler(
            'klippy:connect', self._handle_connect
        )

        self.gcode.register_command(
            'BED_LEVEL_RUN', self.cmd_BED_LEVEL_RUN,
            desc=("Probe each bed screw and report which screws to turn "
                  "and by how much.")
        )

    # ---- Klipper hooks ----

    def get_status(self, eventtime):
        return {'steps': list(self.steps)}

    def _handle_connect(self):
        if self.probe_name:
            obj = self.printer.lookup_object(self.probe_name, None)
            if obj is not None and hasattr(obj, 'run_probe'):
                self._probe_obj = obj
                logging.info("bed_plane_calibrator: bound to probe '%s'",
                             self.probe_name)
                return
            logging.warning(
                "bed_plane_calibrator: probe_name='%s' not found "
                "or has no run_probe()", self.probe_name)
        for name in PROBE_AUTODETECT:
            obj = self.printer.lookup_object(name, None)
            if obj is not None and hasattr(obj, 'run_probe'):
                self._probe_obj = obj
                logging.info(
                    "bed_plane_calibrator: autodetected probe '%s'", name)
                return
        logging.warning(
            "bed_plane_calibrator: no probe object found at connect; "
            "BED_LEVEL_RUN will retry at run time.")

    # ---- Config helpers ----

    def _load_screws(self, config):
        out = []
        for i in itertools.count(1):
            key = 'screw%d' % i
            if config.get(key, None) is None:
                break
            x, y = config.getfloatlist(key, count=2)
            name = config.get('%s_name' % key, key)
            out.append(_Screw(x, y, name))
        if len(out) < 3:
            raise config.error(
                "bed_plane_calibrator: need at least 3 screws (got %d)"
                % len(out)
            )
        return out

    # ---- Main command ----

    def cmd_BED_LEVEL_RUN(self, gcmd):
        toolhead = self.printer.lookup_object('toolhead')
        homed = toolhead.get_status(
            self.printer.get_reactor().monotonic()
        )['homed_axes']
        if 'xyz' not in homed.lower():
            raise gcmd.error(
                "Printer not fully homed (homed='%s'). Run G28 first."
                % homed
            )

        if self._probe_obj is None:
            # Last-chance retry — probe might have been added late.
            self._handle_connect()
        if self._probe_obj is None:
            raise gcmd.error(
                "No probe found. Tried: %s. "
                "Add 'probe_name: <your_probe_section>' to "
                "[bed_plane_calibrator] to override autodetect."
                % ', '.join(PROBE_AUTODETECT)
            )

        gcmd.respond_info("=== BED PLANE CALIBRATION START ===")
        self.steps = []
        positions = self._probe_all_screws(gcmd)
        self._compute_steps(positions, gcmd)

    # ---- Probing ----

    def _move_xy_safe(self, x, y):
        feed = self.travel_speed * 60.0
        self.gcode.run_script_from_command("G90")
        self.gcode.run_script_from_command(
            "G1 Z%.3f F%.0f" % (self.horizontal_move_z, feed)
        )
        self.gcode.run_script_from_command(
            "G1 X%.3f Y%.3f F%.0f" % (x, y, feed)
        )

    def _probe_all_screws(self, gcmd):
        positions = []
        for i, screw in enumerate(self.screws):
            self._move_xy_safe(screw.x, screw.y)
            try:
                pos = self._probe_obj.run_probe(gcmd)
            except Exception as e:
                raise gcmd.error(
                    "Probe failed at screw '%s' (X=%.1f Y=%.1f): %s"
                    % (screw.name, screw.x, screw.y, e)
                )
            positions.append(pos)
            gcmd.respond_info(
                "  %2d/%d  %-14s  X=%6.1f  Y=%6.1f  Z=%+.4f"
                % (i + 1, len(self.screws), screw.name,
                   screw.x, screw.y, pos[2])
            )
        # Final lift so the head is clear before user touches knobs.
        self.gcode.run_script_from_command(
            "G1 Z%.3f F%.0f"
            % (self.horizontal_move_z, self.travel_speed * 60.0)
        )
        return positions

    # ---- Math: plane fit + step generation ----

    def _compute_steps(self, positions, gcmd):
        pitch = self.pitch
        cw_thread = self.thread_name.startswith("CW")

        points = [
            (s.x, s.y, positions[i][2])
            for i, s in enumerate(self.screws)
        ]
        a, b, c = self._fit_plane(points)

        steps = []
        for i, (x, y, z) in enumerate(points):
            z_plane = a * x + b * y + c
            diff = z_plane - z
            if abs(diff) < self.tolerance:
                continue
            turn = diff / pitch
            steps.append({
                'name':  self.screws[i].name,
                'dir':   self._direction(turn, cw_thread),
                'turns': self._format_turns(abs(turn)),
                'error': abs(diff),
            })
        steps.sort(key=lambda s: s['error'], reverse=True)
        self.steps = steps

        if not steps:
            gcmd.respond_info(
                "BED OK -- all corners within +/-%.3f mm" % self.tolerance
            )
        else:
            gcmd.respond_info(
                "%d adjustment(s) ready. Max deviation: %.3f mm. "
                "Run BED_LEVEL_NEXT to walk through them."
                % (len(steps), steps[0]['error'])
            )

    @staticmethod
    def _fit_plane(pts):
        # Least-squares fit z = a*x + b*y + c.
        # Normal equations:
        #   [[sxx sxy sx ]   [a]   [sxz]
        #    [sxy syy sy ] * [b] = [syz]
        #    [sx  sy  n  ]]  [c]   [sz ]
        # Solved by Cramer's rule using cofactor expansion along row 1.
        # NB: the previous expanded form (and the original gist) had a typo
        # ('sxy' where 'sy' belonged) which made `a` go nuts and produced
        # 20+ mm "deviations" out of sub-millimetre probe data. Written via
        # explicit minors here so a one-character slip can't recur.
        n = len(pts)
        sx = sy = sz = sxx = syy = sxy = sxz = syz = 0.0
        for x, y, z in pts:
            sx += x;  sy += y;  sz += z
            sxx += x * x;  syy += y * y;  sxy += x * y
            sxz += x * z;  syz += y * z

        # Minors of the system matrix (cofactor expansion along row 1).
        M11 = syy * n - sy * sy
        M12 = sxy * n - sy * sx
        M13 = sxy * sy - syy * sx

        denom = sxx * M11 - sxy * M12 + sx * M13
        if abs(denom) < 1e-8:
            return 0.0, 0.0, sz / n

        # Replace column 1 of the system matrix with the RHS to get det_a.
        det_a = (
            sxz * M11
            - sxy * (syz * n - sy * sz)
            + sx  * (syz * sy - syy * sz)
        )
        # Replace column 2 of the system matrix with the RHS to get det_b.
        det_b = (
            sxx * (syz * n - sy * sz)
            - sxz * M12
            + sx  * (sxy * sz - syz * sx)
        )

        a = det_a / denom
        b = det_b / denom
        c = (sz - a * sx - b * sy) / n
        return a, b, c

    def _direction(self, turn, cw_thread):
        cw = cw_thread
        if self.view == 'BOTTOM':
            cw = not cw
        if cw:
            return "CW " if turn >= 0 else "CCW"
        return "CCW" if turn >= 0 else "CW "

    @staticmethod
    def _format_turns(turns):
        full = int(math.trunc(turns))
        minutes = int(round((turns - full) * 60.0))
        if minutes == 60:
            full += 1
            minutes = 0
        return "%02d:%02d" % (full, minutes)


def load_config(config):
    return BedPlaneCalibrator(config)
