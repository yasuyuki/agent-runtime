"""PowerShell 7 module directories do not reach a Windows child."""
import os
import unittest
from unittest import mock

from agent_runtime import cli

ZIP = r"C:\Program Files\PowerShell\7\Modules"
MSIX = r"C:\Program Files\WindowsApps\Microsoft.PowerShell_7.7.1.0_x64__8wekyb3d8bbwe\Modules"
MACHINE = r"C:\Program Files\PowerShell\Modules"
USER = r"C:\Users\someone\Documents\PowerShell\Modules"
DESKTOP = [r"C:\Program Files\WindowsPowerShell\Modules",
           r"C:\windows\system32\WindowsPowerShell\v1.0\Modules",
           r"C:\Users\someone\Documents\WindowsPowerShell\Modules"]


def clean(value, key="PSModulePath", platform="nt"):
    with mock.patch("agent_runtime.cli.os.name", platform):
        return cli._child_environment({"KEEP": "x", key: value})


class ChildEnvironmentTests(unittest.TestCase):
    def test_powershell_7_directories_are_removed(self):
        preview = r"C:\Program Files\WindowsApps\Microsoft.PowerShellPreview_7.8.0.1_x64__8wekyb3d8bbwe\Modules"
        for entry in (ZIP, MSIX, MACHINE, USER, preview,
                      r"C:\Program Files\PowerShell\7-preview\Modules",
                      r"D:\apps\PowerShell\7\Modules",
                      ZIP.replace("\\", "/"), MSIX.replace("\\", "/") + "/",
                      ZIP + "\\", ZIP + "\\\\", ZIP.upper(), MSIX.lower(), " " + USER + " "):
            with self.subTest(entry=entry):
                self.assertEqual(clean(";".join([entry, *DESKTOP])),
                                 {"KEEP": "x", "PSModulePath": ";".join(DESKTOP)})

    def test_other_directories_are_preserved_verbatim(self):
        for entry in (*DESKTOP, "C:/Program Files/WindowsPowerShell/Modules/",
                      r"D:\team\Modules", r"D:\team\PowerShell\Modules",
                      r"D:\MyPowerShell\7\Modules", ZIP + r"\Extra",
                      r"C:\Program Files\PowerShell\7", r"D:\7\Modules",
                      r"C:\Program Files\WindowsApps\Other.PowerShell_1.0\Modules"):
            with self.subTest(entry=entry):
                self.assertEqual(clean(entry)["PSModulePath"], entry)
                self.assertEqual(clean(ZIP + ";" + entry)["PSModulePath"], entry)

    def test_order_and_empty_segments_are_preserved(self):
        self.assertEqual(clean(";".join([r"D:\b\\", USER, "", MSIX, r"D:\a", ""]))["PSModulePath"],
                         r"D:\b\\;;D:\a;")

    def test_environment_key_matches_in_any_case(self):
        for key in ("PSMODULEPATH", "psmodulepath", "PSModulePath"):
            with self.subTest(key=key):
                self.assertEqual(clean(ZIP + ";" + DESKTOP[0], key), {"KEEP": "x", key: DESKTOP[0]})

    def test_unset_stays_unset_and_an_emptied_value_is_omitted(self):
        with mock.patch("agent_runtime.cli.os.name", "nt"):
            self.assertEqual(cli._child_environment({"KEEP": "x"}), {"KEEP": "x"})
        self.assertEqual(clean(ZIP + ";" + MSIX + ";"), {"KEEP": "x"})
        self.assertEqual(clean(""), {"KEEP": "x", "PSModulePath": ""})

    def test_other_platforms_are_untouched(self):
        self.assertEqual(clean(ZIP + ";" + USER, platform="posix")["PSModulePath"], ZIP + ";" + USER)

    def test_run_launches_with_the_cleaned_environment(self):
        plan = {"command": ["vendor", "x"], "handoff": None, "notices": []}
        inherited = ";".join([ZIP, *DESKTOP])
        with mock.patch.dict(os.environ, {"PSMODULEPATH": inherited}), \
             mock.patch("agent_runtime.cli.os.name", "nt"), \
             mock.patch.object(cli, "_plan", return_value=plan), \
             mock.patch.object(cli, "_launch", return_value=7) as launch:
            self.assertEqual(cli._run("codex", [], None), 7)
            self.assertEqual(os.environ["PSMODULEPATH"], inherited)
        command, env = launch.call_args.args
        self.assertEqual(command, ["vendor", "x"])
        self.assertEqual(env["PSMODULEPATH"], ";".join(DESKTOP))


if __name__ == "__main__":
    unittest.main()
