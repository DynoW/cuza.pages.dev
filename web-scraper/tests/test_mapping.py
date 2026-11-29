from __future__ import annotations

import unittest
from pathlib import Path

from cuza_scraper.mapping import (
    build_r2_key,
    build_upload_keys,
    clean_filename,
    collect_pascal_subcategories,
    extract_subcategory_from_pdf_name,
    extract_subject_from_pdf_name,
    is_lro_pdf,
)


class SubjectMappingTests(unittest.TestCase):
    def test_subject_and_subcategory_table(self) -> None:
        cases = [
            (
                "E_a_romana_real_tehn_2027_bar_model.pdf",
                "romana",
                "real",
                "romana/pages/real/2027/Model/E_a_romana_real_tehn_2027_bar_model.pdf",
            ),
            (
                "E_a_romana_uman_ped_2027_var_model.pdf",
                "romana",
                "uman",
                "romana/pages/uman/2027/Model/E_a_romana_uman_ped_2027_var_model.pdf",
            ),
            (
                "E_c_matematica_M_mate-info_2027_var_model.pdf",
                "mate",
                "mate-info",
                "mate/pages/mate-info/2027/Model/E_c_matematica_M_mate-info_2027_var_model.pdf",
            ),
            (
                "E_c_matematica_M_pedagogic_2027_var_model.pdf",
                "mate",
                "pedagogic",
                "mate/pages/pedagogic/2027/Model/E_c_matematica_M_pedagogic_2027_var_model.pdf",
            ),
            (
                "E_c_matematica_M_st-nat_2027_var_model.pdf",
                "mate",
                "st-nat",
                "mate/pages/st-nat/2027/Model/E_c_matematica_M_st-nat_2027_var_model.pdf",
            ),
            (
                "E_c_matematica_M_tehnologic_2027_var_model.pdf",
                "mate",
                "tehnologic",
                "mate/pages/tehnologic/2027/Model/E_c_matematica_M_tehnologic_2027_var_model.pdf",
            ),
            (
                "E_c_istorie_2027_var_model.pdf",
                "istorie",
                "bac",
                "istorie/pages/bac/2027/Model/E_c_istorie_2027_var_model.pdf",
            ),
            (
                "E_d_anat_fiz_gen_ec_um_2027_var_model.pdf",
                "anat",
                "bac",
                "anat/pages/bac/2027/Model/E_d_anat_fiz_gen_ec_um_2027_var_model.pdf",
            ),
            (
                "E_d_bio_veg_anim_2027_var_model.pdf",
                "bio",
                "bac",
                "bio/pages/bac/2027/Model/E_d_bio_veg_anim_2027_var_model.pdf",
            ),
            (
                "E_d_chimie_anorganica_2027_var_model.pdf",
                "chimie",
                "anorganica",
                "chimie/pages/anorganica/2027/Model/E_d_chimie_anorganica_2027_var_model.pdf",
            ),
            (
                "E_d_chimie_organica_2027_var_model.pdf",
                "chimie",
                "organica",
                "chimie/pages/organica/2027/Model/E_d_chimie_organica_2027_var_model.pdf",
            ),
            (
                "E_d_fizica_tehnologic_2027_var_model.pdf",
                "fizica",
                "tehnologic",
                "fizica/pages/tehnologic/2027/Model/E_d_fizica_tehnologic_2027_var_model.pdf",
            ),
            (
                "E_d_fizica_teoretic_vocational_2027_var_model.pdf",
                "fizica",
                "teoretic",
                "fizica/pages/teoretic/2027/Model/E_d_fizica_teoretic_vocational_2027_var_model.pdf",
            ),
            (
                "E_d_geografie_2027_var_model.pdf",
                "geo",
                "bac",
                "geo/pages/bac/2027/Model/E_d_geografie_2027_var_model.pdf",
            ),
            (
                "E_d_Informatica_2027_sp_MI_C_var_model.pdf",
                "info",
                "mate-info-c",
                "info/pages/mate-info-c/2027/Model/E_d_Informatica_2027_sp_MI_C_var_model.pdf",
            ),
            (
                "E_d_Informatica_2027_sp_MI_Pascal_var_model.pdf",
                "info",
                "mate-info-pascal",
                "info/pages/mate-info-pascal/2027/Model/E_d_Informatica_2027_sp_MI_Pascal_var_model.pdf",
            ),
            (
                "E_d_Informatica_2027_sp_SN_C_var_model.pdf",
                "info",
                "st-nat-c",
                "info/pages/st-nat-c/2027/Model/E_d_Informatica_2027_sp_SN_C_var_model.pdf",
            ),
            (
                "E_d_Informatica_2027_sp_SN_Pascal_var_model.pdf",
                "info",
                "st-nat-pascal",
                "info/pages/st-nat-pascal/2027/Model/E_d_Informatica_2027_sp_SN_Pascal_var_model.pdf",
            ),
            (
                "E_d_economie_2027_var_model.pdf",
                "economie",
                "bac",
                "economie/pages/bac/2027/Model/E_d_economie_2027_var_model.pdf",
            ),
            (
                "E_d_filosofie_2027_var_model.pdf",
                "filosofie",
                "bac",
                "filosofie/pages/bac/2027/Model/E_d_filosofie_2027_var_model.pdf",
            ),
            (
                "E_d_logica_2027_var_model.pdf",
                "logica",
                "bac",
                "logica/pages/bac/2027/Model/E_d_logica_2027_var_model.pdf",
            ),
            (
                "E_d_psihologie_2027_var_model.pdf",
                "psihologie",
                "bac",
                "psihologie/pages/bac/2027/Model/E_d_psihologie_2027_var_model.pdf",
            ),
            (
                "E_d_sociologie_2027_var_model.pdf",
                "sociologie",
                "bac",
                "sociologie/pages/bac/2027/Model/E_d_sociologie_2027_var_model.pdf",
            ),
        ]

        for filename, subject, subcategory, expected_key in cases:
            with self.subTest(filename=filename):
                self.assertEqual(
                    extract_subject_from_pdf_name(filename), subject
                )
                self.assertEqual(
                    extract_subcategory_from_pdf_name(filename), subcategory
                )
                key, cleaned = build_r2_key(filename, "Model", "2027")
                self.assertEqual(key, expected_key)
                self.assertEqual(cleaned, filename)

    def test_unknown_subject_stays_unmapped(self) -> None:
        self.assertIsNone(extract_subject_from_pdf_name("E_z_new_2027.pdf"))
        self.assertEqual(
            build_r2_key("E_z_new_2027.pdf", "Model", "2027"), (None, None)
        )
        self.assertEqual(
            build_upload_keys(Path("E_z_new_2027.pdf"), "Model", "2027"), []
        )

    def test_language_suffix_is_removed_from_key(self) -> None:
        filename = "E_c_istorie_2027_var_model_LRO.pdf"
        self.assertEqual(
            clean_filename(filename), "E_c_istorie_2027_var_model.pdf"
        )
        key, _ = build_r2_key(filename, "Model", "2027")
        self.assertEqual(
            key,
            "istorie/pages/bac/2027/Model/E_c_istorie_2027_var_model.pdf",
        )

    def test_lro_filter(self) -> None:
        self.assertTrue(is_lro_pdf("E_a_romana_2026_LRO.pdf"))
        self.assertTrue(is_lro_pdf("E_a_romana_2026.pdf"))
        self.assertFalse(is_lro_pdf("E_a_romana_2026_LMA.pdf"))
        self.assertFalse(is_lro_pdf("E_a_romana_2026_LGE.pdf"))
        self.assertFalse(
            is_lro_pdf("E_a_romana_pentru_minoritatea_maghiara_2026.pdf")
        )
        self.assertFalse(is_lro_pdf("notes.txt"))

    def test_collect_pascal_subcategories(self) -> None:
        self.assertEqual(
            collect_pascal_subcategories(
                [
                    "E_d_informatica_2027_sp_MI_C_var_model.pdf",
                    "E_d_informatica_2027_sp_MI_Pascal_var_model.pdf",
                    "E_d_informatica_2027_sp_SN_C_var_model.pdf",
                ]
            ),
            {"mate-info-pascal"},
        )


class BaremeMappingTests(unittest.TestCase):
    def test_bareme_is_copied_to_pascal_when_present(self) -> None:
        path = Path("E_d_informatica_2027_sp_MI_bar_model.pdf")
        entries = build_upload_keys(
            path, "Model", "2027", pascal_subcats={"mate-info-pascal"}
        )
        self.assertEqual(
            [key for _, key in entries],
            [
                "info/pages/mate-info-c/2027/Model/E_d_informatica_2027_sp_MI_bar_model.pdf",
                "info/pages/mate-info-pascal/2027/Model/E_d_informatica_2027_sp_MI_bar_model.pdf",
            ],
        )

    def test_bareme_is_not_copied_without_pascal(self) -> None:
        path = Path("E_d_informatica_2027_sp_MI_bar_model.pdf")
        entries = build_upload_keys(
            path, "Model", "2027", pascal_subcats=set()
        )
        self.assertEqual(len(entries), 1)
        self.assertIn("mate-info-c", entries[0][1])
        self.assertNotIn("pascal", entries[0][1])

    def test_st_nat_bareme(self) -> None:
        path = Path("E_d_informatica_2027_sp_SN_bar_model.pdf")
        entries = build_upload_keys(
            path, "Model", "2027", pascal_subcats={"st-nat-pascal"}
        )
        self.assertEqual(len(entries), 2)
        self.assertTrue(all("st-nat-" in key for _, key in entries))


if __name__ == "__main__":
    unittest.main()
