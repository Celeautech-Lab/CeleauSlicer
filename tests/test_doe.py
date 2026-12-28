"""Plans, statistics against published and independent results, plates of a plan, page of the lab."""
import json
import math
import sys
import unittest
from pathlib import Path

import numpy as np
from extra_window import WindowCase, shapes

import doe
from slicer import engine, job, profiles, trials
from slicer.project import Project

sys.path[:0] = [str(Path(__file__).resolve().parent)]


def numbers(k):
    return [doe.Factor(f"x{j}", [10.0 * j, 10.0 * j + 5]) for j in range(k)]


class Plans(unittest.TestCase):
    def test_fractions(self):
        """X^(n-k): every pair of values of two factors comes back as often, and the resolution is the one announced."""
        for x in (2, 3, 4, 5):
            for n in (3, 4, 5, 6, 8, 11, 15):
                for d in doe.available([doe.Factor(str(j), [float(v) for v in range(x)]) for j in range(n)]):
                    if not d.key.startswith("fraction"):
                        continue
                    k = int(d.key[8:])
                    with self.subTest(d.title):
                        r = doe.fraction(x, n, k)
                        self.assertEqual((d.runs, len(np.unique(r, axis=0)), r.shape), (x ** (n - k), x ** (n - k), (x ** (n - k), n)))
                        if x == 2:                               # I = ABD: the product of these columns is always +1
                            for w in doe.relations(2, np.array(doe.best_generators(2, n, k), int)):
                                self.assertTrue((np.prod(2 * r[:, w > 0] - 1, axis=1) == 1).all())
                        for i in range(n):
                            for j in range(i):
                                self.assertTrue((np.bincount(r[:, i] * x + r[:, j], minlength=x * x) == x ** (n - k - 2)).all())
                        if d.resolution >= 4 and n <= 8:         # three factors at a time too
                            for a, b, c in ((0, 1, n - 1), (n - 3, n - 2, n - 1), (0, n - 2, n - 1)):
                                self.assertEqual(len(np.unique(np.bincount(r[:, a] * x * x + r[:, b] * x + r[:, c], minlength=x ** 3))), 1)

    def test_known_resolutions(self):
        best = {(2, 3, 1): 3, (2, 4, 1): 4, (2, 5, 1): 5, (2, 5, 2): 3, (2, 6, 1): 6, (2, 6, 2): 4, (2, 6, 3): 3, (2, 7, 1): 7, (2, 7, 2): 4, (2, 7, 3): 4, (2, 7, 4): 3, (2, 8, 2): 5,
                (2, 8, 3): 4, (2, 8, 4): 4, (2, 9, 2): 6, (2, 15, 11): 3, (3, 4, 1): 4, (3, 4, 2): 3, (3, 5, 1): 5, (3, 5, 2): 3, (3, 10, 6): 4, (3, 13, 10): 3, (4, 5, 3): 3, (4, 6, 3): 4, (5, 6, 4): 3, (5, 6, 3): 4}
        for (x, n, k), r in best.items():
            g = np.array(doe.best_generators(x, n, k), int)
            self.assertEqual(doe.resolution(x, g), r, (x, n, k))
            if x ** k <= 5000:                           # counted a second way
                mix = doe._Mix(x, n - k)
                self.assertEqual(min(mix.add(mix.rank[tuple(v)]) for v in np.concatenate([np.eye(n - k, dtype=int), g])), r if r < 7 else 9)

    def test_generators_typed_by_hand(self):
        g = doe.read_generators(2, 5, 2, "e = bc, D=AB")
        self.assertEqual(doe.write_generators(5, g), "D = AB, E = BC")
        self.assertEqual(doe.write_relation(2, g), "I = ABD = BCE = ACDE")
        three = doe.read_generators(3, 4, 2, "C = AB; D = AB²")
        self.assertEqual(three, ((1, 1), (1, 2)))
        self.assertEqual(doe.write_generators(4, three), "C = AB, D = AB²")
        f = [doe.Factor(c, [0.0, 1.0]) for c in "ABCDE"]
        rows = np.array(doe.build(f, "fraction2", generators="D = AB, E = BC")) * 2 - 1
        self.assertTrue((rows[:, 3] == rows[:, 0] * rows[:, 1]).all() and (rows[:, 4] == rows[:, 1] * rows[:, 2]).all())
        for text in ("D = AB", "D = AB, E = AB", "D = A, E = BC", "D = AZ, E = BC", "D AB, E = BC", "D = AB, D = BC", "D = AA, E = BC", ""):
            with self.assertRaises(ValueError, msg=text):
                doe.read_generators(2, 5, 2, text)

    def test_four_and_five_values(self):
        """Curves up to the number of values, each power saying only what the lower ones do not."""
        for x in (4, 5):
            f = [doe.Factor(c, [10.0 * v for v in range(x)]) for c in "ABC"]
            rows = doe.build(f, "fraction1")
            y = [2 * f[0].code(r[0]) ** (x - 1) - 3 * f[1].code(r[1]) for r in rows]
            a = doe.analyse(f, rows, list(np.array(y) + 1e-4 * np.sin(np.arange(len(y)) * 7.0)), pairs=False)
            self.assertIn((0,) * (x - 1), a.kept.terms)
            self.assertAlmostEqual(a.kept.predict([12.5, 20.0, 0.0])[0], 2 * f[0].code(12.5) ** (x - 1) - 3 * f[1].code(20.0), places=2)
            m = doe.matrix(f, rows, [(0,) * n for n in range(1, x)])
            self.assertTrue(np.allclose((m.T @ m)[3:, 1:3], 0, atol=1e-9))
            self.assertEqual(doe.term_name((0, 0, 0)), "A³")

    def test_other_families(self):
        for n in (12, 20):
            x = doe.plackett_burman(n, n - 1)
            self.assertTrue(np.allclose(x.T @ x, n * np.eye(n - 1)))
            self.assertTrue((x.sum(0) == 0).all())
        for k, n in ((3, 12), (4, 24), (5, 40)):
            self.assertEqual(len(doe.box_behnken(k)), n)
        self.assertEqual([len(doe.composite(k)) for k in (2, 3, 4, 5)], [8, 14, 24, 26])

    def test_real_values_repeats_and_middle(self):
        f = [doe.Factor("T", [200.0, 230.0]), doe.Factor("h", [0.1, 0.3])]
        rows = doe.build(f, "full", centers=2, repeats=2)
        self.assertEqual(len(rows), 10)
        self.assertEqual(rows[-1], [215.0, 0.2])
        self.assertEqual({tuple(r) for r in rows[:8]}, {(200.0, 0.1), (230.0, 0.1), (200.0, 0.3), (230.0, 0.3)})
        c = [doe.Factor("p", ["grid", "gyroid"], True), f[0]]
        self.assertEqual(len(doe.build(c, "full", centers=3)), 4)         # no middle between two names

    def test_fixed_number_of_runs(self):
        """As good as the best known plan when there is one."""
        for k, n in ((3, 8), (4, 8), (3, 4)):
            x = doe.matrix(numbers(k), doe.build(numbers(k), "budget", budget=n), [(j,) for j in range(k)])
            self.assertAlmostEqual(float(np.linalg.det(x.T @ x)), float(n) ** (k + 1), places=3)
        mixed = [doe.Factor("a", ["u", "v", "w"], True), doe.Factor("b", [0.0, 0.5, 1.0]), doe.Factor("c", [1.0, 2.0])]
        rows = doe.build(mixed, "budget", budget=9)
        self.assertEqual(rows, doe.build(mixed, "budget", budget=9))
        self.assertEqual({r[0] for r in rows}, {"u", "v", "w"})
        with self.assertRaises(ValueError):
            doe.build(mixed, "budget", budget=4)


class Statistics(unittest.TestCase):
    def test_laws(self):
        for dof, value in ((1, 12.7062), (2, 4.30265), (5, 2.57058), (10, 2.22814), (30, 2.04227), (1000, 1.96234)):
            self.assertAlmostEqual(doe.t_limit(dof), value, places=4)
        for f, a, b, p in ((4.9646, 1, 10, 0.05), (3.4780, 4, 10, 0.05), (10.0443, 1, 10, 0.01), (161.448, 1, 1, 0.05)):
            self.assertAlmostEqual(doe.f_tail(f, a, b), p, places=5)

    def test_published_example(self):
        """Filtration rate, 2^4 runs without repeats (D. C. Montgomery, Design and Analysis of Experiments)."""
        f = [doe.Factor(n, [0.0, 1.0]) for n in "TPCS"]
        y = [45, 71, 48, 65, 68, 60, 80, 65, 43, 100, 45, 104, 75, 86, 70, 96]
        a = doe.analyse(f, doe.build(f, "full"), y)
        effect = {doe.term_name(line.term): round(line.effect, 3) for line in a.full.lines}
        self.assertEqual({k: effect[k] for k in ("A", "C", "D", "AC", "AD")}, {"A": 21.625, "C": 9.875, "D": 14.625, "AC": -18.125, "AD": 16.625})
        self.assertEqual([doe.term_name(t) for t in a.kept.terms], ["A", "C", "D", "AC", "AD"])
        self.assertAlmostEqual(a.kept.r2, 0.966, places=3)

    def test_repeats_curves_and_names(self):
        """Hand-made case: known coefficients, no noise but one repeated pair."""
        f = [doe.Factor("x", [0.0, 2.0]), doe.Factor("p", ["a", "b", "c"], True)]
        rows = [[x, p] for x in (0.0, 1.0, 2.0) for p in "abc"] * 2
        shift = {"a": 0.0, "b": 3.0, "c": -1.0}
        noise = np.array([0.1] * 9 + [-0.1] * 9)
        y = [5 + 2 * x - 1.5 * (x - 1) ** 2 + shift[p] for x, p in rows] + noise
        a = doe.analyse(f, rows, list(y))
        self.assertEqual(set(a.kept.terms), {(0,), (1,), (0, 0)})
        self.assertAlmostEqual(a.kept.predict([1.5, "b"])[0], 5 + 3 - 0.375 + 3, places=6)
        lines = {line.term: line for line in a.kept.lines}
        self.assertAlmostEqual(lines[(0,)].effect, 4.0, places=6)
        self.assertAlmostEqual(lines[(1,)].effect, 4.0, places=6)
        self.assertEqual(lines[(1,)].dof, 2)
        self.assertAlmostEqual(a.kept.s, 0.1 * math.sqrt(18 / 13), places=6)
        self.assertGreater(a.kept.p_lack, 0.99)

    def test_what_is_mixed_is_said(self):
        f = numbers(4)
        rows = doe.build(f, "fraction1", centers=3)
        kept, mixed = doe.candidates(f, rows)
        names = {doe.term_name(t): {doe.term_name(q) for q in m} for t, m in mixed.items()}
        self.assertEqual({k: names[k] for k in ("AB", "AC", "AD")}, {"AB": {"CD"}, "AC": {"BD"}, "AD": {"BC"}})
        self.assertEqual(names["A²"], {"B²", "C²", "D²"})                 # the middle says that there is a curve, not of which one
        self.assertEqual(len(kept), 8)

    def test_chance_alone_is_not_taken_for_an_effect(self):
        """5 % of false alarms for each effect, whatever measures the noise."""
        rng, f = np.random.default_rng(4), numbers(3)
        rows = doe.build(f, "full", repeats=2)
        wrong = sum(line.p < 0.05 for _ in range(300) for line in doe.fit(f, rows, list(rng.normal(size=16)), [(0,), (1,), (2,)]).lines)
        self.assertAlmostEqual(wrong / 900, 0.05, delta=0.022)
        g = numbers(4)
        rows, found = doe.build(g, "full"), 0
        terms = [(0,), (1,), (2,), (3,), *[(i, j) for j in range(4) for i in range(j)]]
        for _ in range(200):
            fit = doe.fit(g, rows, list(rng.normal(size=16)), terms)
            limit = doe.lenth([line.effect for line in fit.lines])
            found += sum(abs(line.effect) > limit for line in fit.lines)
        self.assertAlmostEqual(found / 2000, 0.05, delta=0.03)

    def test_the_interval_holds_what_it_says(self):
        rng, f = np.random.default_rng(8), numbers(2)
        rows, terms = doe.build(f, "composite", centers=3), [(0,), (1,), (0, 1), (0, 0)]
        inside = 0
        for _ in range(400):
            x = doe.matrix(f, rows, terms)
            beta = rng.normal(size=5) * 3
            fit = doe.fit(f, rows, list(x @ beta + rng.normal(size=len(rows))), terms)
            new = [f[0].real(0.4), f[1].real(-0.8)]
            value, more = fit.predict(new, runs=3)
            true = float(doe.matrix(f, [new], terms)[0] @ beta) + rng.normal(size=3).mean()
            inside += abs(true - value) <= more
        self.assertAlmostEqual(inside / 400, 0.95, delta=0.03)

    def test_best_settings(self):
        f = [doe.Factor("x", [0.0, 10.0]), doe.Factor("y", [-1.0, 1.0]), doe.Factor("p", ["a", "b"], True)]
        rows = [[x, y, p] for x in (0.0, 5.0, 10.0) for y in (-1.0, 0.0, 1.0) for p in "ab"]
        top = [20 - (x - 6.5) ** 2 / 4 - 3 * (y - 0.3) ** 2 + (p == "b") for x, y, p in rows]
        cost = [x for x, _y, _p in rows]
        fits = [doe.analyse(f, rows, v).kept for v in (top, cost)]
        best = doe.optimize(f, fits[:1], [doe.Goal("max", 10, 21)])
        self.assertAlmostEqual(best.row[0], 6.5, delta=0.02)
        self.assertAlmostEqual(best.row[1], 0.3, delta=0.01)
        self.assertEqual(best.row[2], "b")
        cheap = doe.optimize(f, fits, [doe.Goal("max", 10, 21), doe.Goal("min", 0, 10)])
        self.assertLess(cheap.row[0], 5.5)
        aim = doe.optimize(f, fits[1:], [doe.Goal("target", 2, 5, 3.0)])
        self.assertAlmostEqual(aim.row[0], 3.0, delta=0.02)
        self.assertAlmostEqual(aim.score, 1.0, places=2)


def project(bed=220):
    return Project({"printer": profiles.printer("klipper", "direct", bed_x=bed, bed_y=bed, bed_z=250, nozzle_diameter=0.4)})


def experiment(piece="bending_XY", design="full", **more):
    e = trials.Experiment("Essai", [trials.Factor("nozzle_temperature", "", [200.0, 220.0]), trials.Factor("layer_height", "", [0.12, 0.28]), trials.Factor("outer_wall_speed", "", [30.0, 60.0])],
                          [trials.Response("Force", "N"), trials.Response("Time", "min", "min", auto="time")], design, piece, **more)
    e.plan()
    return e


class Parts(unittest.TestCase):
    def test_every_part_has_its_settings(self):
        for piece in trials.PIECES:
            with self.subTest(piece):
                p, e = project(), experiment(piece, repeats=2)
                own = (shapes.box(20, 20, 5), {"wall_count": 5}) if piece == trials.OWN else None
                plates = trials.plates(p, e, own)
                self.assertEqual(sorted(i.name for q in plates for i in q.items), sorted(f"n° {n}" for n in range(1, 17)))
                runs = {f"n° {r.number}": r for r in e.runs}
                for n, q in enumerate(plates, 1):
                    self.assertEqual(p.problems(q), [])
                    for i in q.items:
                        r = runs[i.name]
                        cfg = p.item_config(q, i)
                        self.assertEqual([cfg["nozzle_temperature"], cfg["layer_height"], cfg["outer_wall_speed"], r.plate], [*r.values, n])
                out = job.slice_plate(p, plates[0])
                self.assertEqual((engine.hits(out.moves, 220, 220)[0], out.damaged), (0, []))

    def test_order_is_random_but_the_same_again(self):
        a, b, c = experiment(seed=1), experiment(seed=1), experiment(seed=2)
        self.assertEqual([r.values for r in a.runs], [r.values for r in b.runs])
        self.assertNotEqual([r.values for r in a.runs], [r.values for r in c.runs])
        self.assertEqual(len({r.plate for r in a.runs}), 2)                # one temperature for each plate
        self.assertEqual(len({r.plate for r in experiment(alone=True).runs}), 8)

    def test_fraction_with_three_values(self):
        f = [trials.Factor("nozzle_temperature", "", [200.0, 210.0, 220.0]), trials.Factor("layer_height", "", [0.1, 0.2, 0.3]), trials.Factor("infill_pattern", "", ["grid", "gyroid", "cubic"], True),
             trials.Factor("outer_wall_speed", "", [30.0, 60.0, 90.0])]
        e = trials.Experiment("L9", f, [trials.Response("Force")], "fraction2", "tile", generators="C = AB, D = AB²")
        e.plan()
        self.assertEqual((len(e.runs), e.pairs, len({r.plate for r in e.runs})), (9, False, 3))
        self.assertEqual(sum(len(q.items) for q in trials.plates(project(), e)), 9)
        again = trials.read("L9", json.loads(json.dumps(e.to_dict())))
        self.assertEqual(again.generators, e.generators)
        with self.assertRaises(ValueError):
            trials.read("x", {**e.to_dict(), "design": "fraction3"})

    def test_too_many_for_a_plate(self):
        p, e = project(130), experiment("cube", repeats=10)
        plates = trials.plates(p, e)
        self.assertGreater(len(plates), 2)
        self.assertEqual(sum(len(q.items) for q in plates), 80)
        self.assertEqual({r.plate for r in e.runs}, set(range(1, len(plates) + 1)))

    def test_measured_by_the_slicer(self):
        p, e = project(), experiment("tile")
        trials.measure(p, e)
        thin, thick = ([r.results["Time"] for r in e.runs if r.values[1] == h] for h in (0.12, 0.28))
        self.assertGreater(min(thin), max(thick))

    def test_kept_and_read_again(self):
        e = experiment(centers=2)
        for r in e.runs:
            r.results["Force"] = 50.0 + r.values[1] * 100
        e.terms["Force"] = [(0,), (0, 1)]
        e.runs[2].out = True
        again = trials.read("Essai", json.loads(json.dumps(e.to_dict())))
        self.assertEqual(again.to_dict(), e.to_dict())
        self.assertEqual(again.analyse("Force").kept.terms, [(0,), (1,), (0, 1)])                # a pair keeps its settings
        for bad in ({"factors": [{"key": "bed_x", "values": [1, 2]}]}, {"factors": [{"key": "", "name": "a", "values": [1]}]}, {"runs": [{"number": 1, "plate": 1, "values": [1]}]}):
            with self.assertRaises((ValueError, KeyError, TypeError)):
                trials.read("x", {**e.to_dict(), **bad})

    def test_table_for_a_spreadsheet(self):
        import tempfile
        e = experiment()
        path = Path(tempfile.mkdtemp()) / "a.csv"
        trials.export(e, path)
        lines = path.read_text(encoding="utf-8-sig").splitlines()
        self.assertEqual(len(lines), 9)
        text = "No.;Force\n" + "\n".join(f"{r.number};{r.number},5" for r in reversed(e.runs)) + "\n99;1\n"
        self.assertEqual(trials.load_results(e, text), 8)
        self.assertEqual([r.results["Force"] for r in e.runs], [r.number + 0.5 for r in e.runs])
        with self.assertRaises(ValueError):
            trials.load_results(e, "a;b\n1;2\n")

    def test_confirmation_is_not_in_the_model(self):
        e = experiment(repeats=2)
        rng = np.random.default_rng(0)
        for r in e.runs:
            r.results["Force"] = 50 + 0.5 * (r.values[0] - 210) - 40 * (r.values[1] - 0.2) + rng.normal(0, 0.5)
        e.responses = e.responses[:1]
        before = e.best()[1]
        trials.confirmation(e, before.row, 3)
        for r in e.runs[-3:]:
            r.results["Force"] = 0.0
        self.assertEqual(e.best()[1].values, before.values)
        self.assertEqual([r.number for r in e.runs[-3:]], [17, 18, 19])
        self.assertAlmostEqual(before.row[0], 220, places=3)
        self.assertAlmostEqual(before.row[1], 0.12, places=3)


class Page(WindowCase):
    def settle(self, view):
        self.wait(lambda: view._task is None)

    def test_from_the_plan_to_the_profile(self):
        from ui import i18n
        from ui.plan_dialog import PlanDialog
        w = self.w
        view = w.lab_page.plans
        w.go(w.lab_page)
        w.lab_page.view._buttons["plans"].click()
        d = PlanDialog(w, w.ws.project, set())
        for goal in ("screen", "understand", "optimize"):
            d.goal._buttons[goal].click()
            self.assertEqual(d.design().goal, goal)
        d.goal._buttons["understand"].click()
        self.assertEqual(d.design().key, "full")
        d.add("infill_pattern")
        self.assertIn("full", [x.data(256).key for x in (d.list.item(n) for n in range(d.list.count()))])
        d.remove(d.factors[-1])
        d.levels.setCurrentIndex(1)
        d._levels()
        d.goal._buttons["screen"].click()
        self.assertEqual((d.design().key, d.design().runs, d.generators.text()), ("fraction1", 9, "C = AB"))
        d.generators.setText("C = AB²")
        d.update_plan()
        self.assertTrue(d.ok.isEnabled())
        self.assertEqual(d._args["generators"], "C = AB²")
        d.generators.setText("C = A")
        d.update_plan()
        self.assertFalse(d.ok.isEnabled())
        d.levels.setCurrentIndex(0)
        d._levels()
        d.goal._buttons["understand"].click()
        d.name.setText("")
        self.assertFalse(d.ok.isEnabled())
        d.name.setText("Q")
        d.factors[0].low.setValue(200)
        d.factors[0].high.setValue(220)
        d.repeats_line[1].setValue(2)
        d.ok.click()
        e = d.experiment
        self.assertEqual((len(e.runs), e.name), (16, "Q"))
        view.make(e)
        self.settle(view)
        self.assertEqual(sum(len(q.items) for q in w.ws.project.plates), 16)
        w.go(w.lab_page)
        e = view.e
        self.assertTrue(all("Print time" in r.results for r in e.runs))
        column = view._first
        for n, r in enumerate(e.runs):                   # typed by hand, one of them with a comma
            view.table.item(n, column).setText(f"{50 + (r.values[0] - 210) + 0.3 * (-1) ** n:.2f}".replace(".", ","))
        self.assertIsNotNone(view.a)
        self.assertEqual(max(view.a.kept.lines, key=lambda q: abs(q.effect)).term, (0,))
        for key in view.kind._buttons:
            view.kind._buttons[key].click()
            view.stack.currentWidget().grab()
        view.goals.cellWidget(1, 1).setCurrentIndex(3)
        view._wish(1, "")
        self.assertIn("220", view.advice.text())
        view.write()
        self.assertEqual(w.ws.project.config["filament"]["nozzle_temperature"], 220)
        self.assertNotEqual(w.ws.project.config["process"]["layer_height"], 0.0)
        view.confirm()
        self.settle(view)
        self.assertEqual([r.number for r in view.e.runs if r.check], [17, 18, 19])
        self.assertEqual(len(w.ws.plate.items), 3)
        view.refresh()                                   # read again from the disk
        self.assertEqual(len(view.e.runs), 19)
        import share
        entry, = share.mine(share.PLAN)
        file = share.write(self.dir / "p", [entry])
        back, = share.read(file)
        self.assertEqual(share.state(back), "same")
        before = i18n.language
        i18n.set_language("fr")
        try:
            for text in (view.about.text(), view.verdict.text()):
                self.assertTrue(text)
        finally:
            i18n.set_language(before)

    def test_own_part_and_paste(self):
        from PySide6.QtGui import QGuiApplication
        w = self.w
        view = w.lab_page.plans
        e = experiment(trials.OWN)
        from unittest import mock

        from ui import dialogs
        with mock.patch.object(dialogs, "error") as said:
            view.make(e)
            self.settle(view)
        self.assertIn("Select an object", said.call_args[0][2])
        view.make(e, (shapes.box(15, 15, 4), {}))
        self.settle(view)
        view.table.setCurrentCell(0, view._first)
        QGuiApplication.clipboard().setText("1,5\n2.5\nx\n")
        view.paste()
        self.assertEqual([r.results.get("Force") for r in view.e.runs[:4]], [1.5, 2.5, None, None])


if __name__ == "__main__":
    unittest.main()
