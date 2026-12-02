import unittest

from unittest.mock import patch, Mock
from types import SimpleNamespace
from fastapi import HTTPException

from backend.resources import check_start_resources


class TestResources(unittest.TestCase):

    def setUp(self):
        self.vm = Mock()

        # VM avec 1024 Mio de RAM
        self.vm.info.return_value = (
            5, 1048576, 1048576, 1, 0
        )

    @patch("backend.resources.shutil.disk_usage")
    @patch("backend.resources.memory_info")
    def test_sufficient_resources(self, memory, disk):
        memory.return_value = {
            "available_mb": 4096
        }

        disk.return_value = SimpleNamespace(
            free=10 * 1024**3
        )

        check_start_resources(self.vm)

    @patch("backend.resources.memory_info")
    def test_insufficient_ram(self, memory):
        memory.return_value = {
            "available_mb": 1000
        }

        with self.assertRaises(HTTPException) as ctx:
            check_start_resources(self.vm)

        self.assertEqual(ctx.exception.status_code, 409)

        self.assertEqual(
            ctx.exception.detail,
            "RAM insuffisante pour demarrer la VM"
        )

    @patch("backend.resources.shutil.disk_usage")
    @patch("backend.resources.memory_info")
    def test_insufficient_disk(self, memory, disk):
        memory.return_value = {
            "available_mb": 4096
        }

        disk.return_value = SimpleNamespace(
            free=1024**3
        )

        with self.assertRaises(HTTPException) as ctx:
            check_start_resources(self.vm)

        self.assertEqual(ctx.exception.status_code, 409)

        self.assertEqual(
            ctx.exception.detail,
            "Espace physique insuffisant"
        )


if __name__ == "__main__":
    unittest.main()
