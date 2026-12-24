import unittest
from datetime import date

from travel_history import apply_corrections, clip, export_trips, make_trip, render


def trip(start, end, place="Lima", country="Peru"):
    return make_trip(start, end, place, country)


class TravelHistoryTest(unittest.TestCase):
    def test_splits_a_stay_at_new_year(self):
        text = render([trip("2030-11-20", "2031-02-10")])
        self.assertEqual(text, "# Travel history\n\n## 2030\n\n- November 20 - December 31 : Lima, Peru\n"
                               "\n## 2031\n\n- January 1 - February 10 : Lima, Peru\n")

    def test_groups_full_years_in_one_place(self):
        text = render([trip("2001-01-01", "2005-06-30")])
        self.assertIn("## 2001 - 2004\n\n- January 1 - December 31 : Lima, Peru\n\n## 2005\n", text)

    def test_does_not_group_full_years_in_different_places(self):
        text = render([trip("2020-01-01", "2020-12-31"), trip("2021-01-01", "2021-12-31", "Oslo", "Norway")])
        self.assertIn("## 2020\n", text)
        self.assertIn("## 2021\n", text)

    def test_labels(self):
        self.assertIn("- May 5 : Singapore\n",
                      render([trip("2030-05-05", "2030-05-05", "Singapore", "Singapore")]))
        self.assertIn("New Town, Panama", render([trip("2030-07-01", "2030-07-09", "new town", "Panama")]))

    def test_clip_drops_future_and_shortens_the_current_stay(self):
        trips = [trip("2026-01-01", "2026-06-01"), trip("2026-06-01", "2026-08-01")]
        self.assertEqual(clip(trips, date(2026, 3, 1)), [trip("2026-01-01", "2026-03-01")])

    def test_corrections_replace_the_export_from_their_date(self):
        exported = export_trips({"trips": [
            {"date_start": s, "date_end": e, "place": "Lima", "country": "Peru"}
            for s, e in [("2032-01-01", "2032-05-01"), ("2031-03-01", "2031-03-20"), ("2031-02-01", "2031-03-05")]]})
        fixed = {"start": "2031-03-02", "end": "2031-04-10", "place": "Oslo", "country": "Norway"}
        self.assertEqual(apply_corrections(exported, {"from": "2031-03-01", "trips": [fixed]}),
                         [trip("2031-02-01", "2031-03-01"), trip("2031-03-02", "2031-04-10", "Oslo", "Norway")])

    def test_rejects_a_correction_before_its_from_date(self):
        early = {"start": "2031-02-01", "end": "2031-03-10", "place": "Oslo", "country": "Norway"}
        with self.assertRaises(ValueError):
            apply_corrections([], {"from": "2031-03-01", "trips": [early]})

    def test_inserts_a_short_trip_inside_a_stay(self):
        short = {"start": "2030-07-04", "end": "2030-07-07", "place": "Cairo", "country": "Egypt"}
        cairo = trip("2030-07-04", "2030-07-07", "Cairo", "Egypt")
        self.assertEqual(sorted(apply_corrections([trip("2030-06-01", "2030-08-01")], {"insert": [short]})),
                         [trip("2030-06-01", "2030-07-04"), cairo, trip("2030-07-07", "2030-08-01")])

    def test_insert_across_two_stays_and_over_a_whole_stay(self):
        short = {"start": "2030-07-04", "end": "2030-07-07", "place": "Cairo", "country": "Egypt"}
        cairo = trip("2030-07-04", "2030-07-07", "Cairo", "Egypt")
        stays = [trip("2030-06-01", "2030-07-04"), trip("2030-07-05", "2030-07-06", "Quito", "Ecuador"),
                 trip("2030-07-06", "2030-08-01", "Oslo", "Norway")]
        self.assertEqual(sorted(apply_corrections(stays, {"insert": [short]})),
                         [trip("2030-06-01", "2030-07-04"), cairo, trip("2030-07-07", "2030-08-01", "Oslo", "Norway")])

    def test_insert_keeps_a_one_day_stay_on_its_travel_days(self):
        short = {"start": "2030-07-04", "end": "2030-07-07", "place": "Cairo", "country": "Egypt"}
        for day in ("2030-07-04", "2030-07-07"):
            quito = trip(day, day, "Quito", "Ecuador")
            self.assertIn(quito, apply_corrections([quito], {"insert": [short]}))

    def test_rejects_incomplete_or_misspelled_corrections(self):
        for bad in ({"from": "2031-03-01"}, {"trips": []}, {"inserts": []}):
            with self.assertRaises(ValueError):
                apply_corrections([], bad)

    def test_joins_back_to_back_stays_in_one_place(self):
        text = render([trip("2030-01-01", "2030-06-01"), trip("2030-06-01", "2032-12-31")])
        self.assertEqual(text, "# Travel history\n\n## 2030 - 2032\n\n- January 1 - December 31 : Lima, Peru\n")

    def test_rejects_reversed_dates(self):
        with self.assertRaises(ValueError):
            trip("2026-02-01", "2026-01-01")


if __name__ == "__main__":
    unittest.main()
