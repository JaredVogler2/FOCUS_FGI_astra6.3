"""Record the actual browser and anonymous benchmark capacity limits."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from fleet_benchmark import resource_limits


class ResourceTests(unittest.TestCase):
    def test_machine_values_only(self):
        empty = dict(cpu_quota="unreported", memory_gib="unreported")
        with TemporaryDirectory() as directory:
            root = Path(directory)
            self.assertEqual(resource_limits(root), empty)
            cpu, memory = root / "cpu.max", root / "memory.max"
            cpu.write_text("max 100000")
            memory.write_text("max")
            self.assertEqual(resource_limits(root), empty)
            cpu.write_text("200000 0")
            memory.write_text("invalid")
            self.assertEqual(resource_limits(root), empty)
            cpu.write_text("350000 100000")
            self.assertEqual(resource_limits(root), empty | {"cpu_quota": "3.5"})
            memory.write_text(str(16 * 2**30))
            self.assertEqual(
                resource_limits(root), dict(cpu_quota="3.5", memory_gib="16")
            )
