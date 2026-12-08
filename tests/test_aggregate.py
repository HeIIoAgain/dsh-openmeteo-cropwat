# SPDX-License-Identifier: MIT
# -*- coding: utf-8 -*-
"""Offline unit tests for the aggregation and parsing helpers."""

import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))

import fetch_weather as fw  # noqa: E402


def day(**values):
    base = {"tmax": 10.0, "tmin": 0.0, "rh_mean": 50.0, "wind_kmh": 10.0,
            "rad_mj": 15.0, "sunshine_s": 36000.0, "precip_mm": 0.0, "et0_mm": 3.0}
    base.update(values)
    return base


class TestParsing(unittest.TestCase):
    def test_split_tokens_keeps_coordinates(self):
        tokens = fw.split_tokens("呼和浩特,阿拉善左旗@38.844,105.668,1051,包头")
        self.assertEqual(tokens, ["呼和浩特", "阿拉善左旗@38.844,105.668,1051", "包头"])

    def test_split_tokens_accepts_chinese_comma(self):
        self.assertEqual(fw.split_tokens("A，B"), ["A", "B"])

    def test_split_tokens_pairs_bare_coordinates(self):
        self.assertEqual(fw.split_tokens("40.81,111.65,40.65,109.84"),
                         ["40.81,111.65", "40.65,109.84"])

    def test_split_tokens_keeps_three_coordinate_numbers(self):
        self.assertEqual(fw.split_tokens("A@1.5,2.5,900,B"),
                         ["A@1.5,2.5,900", "B"])

    def test_parse_site_with_coordinates(self):
        site = fw.parse_site("测试站@38.844,105.668,1051")
        self.assertEqual(site["name"], "测试站")
        self.assertAlmostEqual(site["lat"], 38.844)
        self.assertAlmostEqual(site["lon"], 105.668)
        self.assertAlmostEqual(site["elev"], 1051)

    def test_parse_site_bare_coordinates(self):
        site = fw.parse_site("38.844,105.668")
        self.assertEqual(site["name"], "38.844_105.668")

    def test_parse_site_rejects_bad_coordinates(self):
        with self.assertRaises(ValueError):
            fw.parse_site("坏站点@38.844")

    def test_slug(self):
        self.assertEqual(fw.slug("呼和浩特"), "呼和浩特")
        self.assertEqual(fw.slug("a/b c"), "a_b_c")


class TestAggregation(unittest.TestCase):
    def test_monthly_means_and_totals(self):
        rows = {
            "2020-01-01": day(tmax=10, tmin=0, wind_kmh=10, precip_mm=1, et0_mm=2, sunshine_s=36000),
            "2020-01-02": day(tmax=20, tmin=10, wind_kmh=20, precip_mm=3, et0_mm=4, sunshine_s=18000),
        }
        monthly = fw.monthly_table(rows)
        self.assertEqual(len(monthly), 1)
        m = monthly[0]
        self.assertEqual(m["days"], 2)
        self.assertAlmostEqual(m["tmax"], 15.0)
        self.assertAlmostEqual(m["tmin"], 5.0)
        self.assertAlmostEqual(m["wind_kmd"], 15.0 * 24)   # mean km/h -> km/day
        self.assertAlmostEqual(m["sun_h"], 7.5)            # 10h and 5h -> 7.5h
        self.assertAlmostEqual(m["rain_mm"], 4.0)          # monthly total
        self.assertAlmostEqual(m["et0_mm"], 6.0)

    def test_monthly_handles_all_null_month(self):
        rows = {
            "2020-02-01": day(tmax=None, tmin=None, rh_mean=None, wind_kmh=None,
                              rad_mj=None, sunshine_s=None, precip_mm=None, et0_mm=None),
        }
        monthly = fw.monthly_table(rows)
        self.assertEqual(len(monthly), 1)
        self.assertIsNone(monthly[0]["tmax"])
        self.assertIsNone(monthly[0]["wind_kmd"])
        self.assertIsNone(monthly[0]["sun_h"])

    def test_normals_average_across_years(self):
        monthly = [
            {"month": 1, "tmax": 0.0, "tmin": -10.0, "rh": 50.0, "wind_kmd": 240.0,
             "sun_h": 8.0, "rain_mm": 2.0, "et0_mm": 20.0},
            {"month": 1, "tmax": 2.0, "tmin": -8.0, "rh": 54.0, "wind_kmd": 264.0,
             "sun_h": 8.4, "rain_mm": 4.0, "et0_mm": 24.0},
        ]
        norm = fw.normals(monthly)
        self.assertEqual(len(norm), 1)
        n = norm[0]
        self.assertAlmostEqual(n["tmax"], 1.0)
        self.assertAlmostEqual(n["tmin"], -9.0)
        self.assertAlmostEqual(n["rain_mm"], 3.0)
        self.assertAlmostEqual(n["et0_mm"], 22.0)
        self.assertEqual(n["years"], 2)

    def test_normals_skip_months_without_data(self):
        monthly = [{"month": 1, "tmax": 0.0, "tmin": 0.0, "rh": 0.0, "wind_kmd": 0.0,
                    "sun_h": 0.0, "rain_mm": 0.0, "et0_mm": 0.0}]
        self.assertEqual([r["month"] for r in fw.normals(monthly)], [1])

    def test_normals_with_none_values(self):
        monthly = [
            {"month": 7, "tmax": None, "tmin": 10.0, "rh": None, "wind_kmd": 100.0,
             "sun_h": None, "rain_mm": None, "et0_mm": 5.0},
            {"month": 7, "tmax": 20.0, "tmin": 20.0, "rh": 40.0, "wind_kmd": 200.0,
             "sun_h": 10.0, "rain_mm": 10.0, "et0_mm": 7.0},
        ]
        n = fw.normals(monthly)[0]
        self.assertAlmostEqual(n["tmax"], 20.0)
        self.assertAlmostEqual(n["tmin"], 15.0)


if __name__ == "__main__":
    unittest.main()
