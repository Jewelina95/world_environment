"""
Unit tests for WorldSpec component.
"""

import unittest
import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from world_spec import WorldSpec


class TestWorldSpec(unittest.TestCase):
    """Test cases for WorldSpec class."""

    def setUp(self):
        """Set up test fixtures."""
        self.allowed_tools = {
            "NavigationRobot": ["move", "wait", "escort"],
            "InformationCollectionRobot": ["ask_question", "collect_data"],
            "InformationDisplayRobot": ["show_content", "display_map"]
        }

        self.rooms = [
            "ED1", "ED2", "ED3", "staff_lounge", "orientation_room",
            "ICU", "surgery_prep"
        ]

        self.hard_constraints = {
            "restricted_zones": ["ICU", "surgery_prep"],
            "immobile_executors": ["InformationDisplayRobot"],
            "max_room_capacity": {"default": 3, "staff_lounge": 5},
            "privacy_restrictions": {"ICU": {"recording": False}}
        }

        self.world_spec = WorldSpec(
            allowed_tools_per_executor=self.allowed_tools,
            rooms=self.rooms,
            hard_constraints=self.hard_constraints
        )

    def test_initialization(self):
        """Test WorldSpec initialization."""
        self.assertEqual(len(self.world_spec.rooms), 7)
        self.assertEqual(len(self.world_spec.allowed_tools_per_executor), 3)
        self.assertIn("restricted_zones", self.world_spec.hard_constraints)

    def test_is_tool_allowed_valid(self):
        """Test is_tool_allowed with valid tool."""
        self.assertTrue(
            self.world_spec.is_tool_allowed("NavigationRobot", "move")
        )
        self.assertTrue(
            self.world_spec.is_tool_allowed("InformationCollectionRobot", "ask_question")
        )

    def test_is_tool_allowed_invalid(self):
        """Test is_tool_allowed with invalid tool."""
        self.assertFalse(
            self.world_spec.is_tool_allowed("NavigationRobot", "ask_question")
        )
        self.assertFalse(
            self.world_spec.is_tool_allowed("InformationDisplayRobot", "move")
        )

    def test_is_tool_allowed_unknown_executor(self):
        """Test is_tool_allowed with unknown executor."""
        self.assertFalse(
            self.world_spec.is_tool_allowed("UnknownRobot", "move")
        )

    def test_is_room_valid(self):
        """Test is_room_valid with valid rooms."""
        self.assertTrue(self.world_spec.is_room_valid("ED1"))
        self.assertTrue(self.world_spec.is_room_valid("staff_lounge"))
        self.assertTrue(self.world_spec.is_room_valid("ICU"))

    def test_is_room_invalid(self):
        """Test is_room_valid with invalid rooms."""
        self.assertFalse(self.world_spec.is_room_valid("InvalidRoom"))
        self.assertFalse(self.world_spec.is_room_valid("ED99"))

    def test_is_zone_restricted(self):
        """Test is_zone_restricted."""
        self.assertTrue(self.world_spec.is_zone_restricted("ICU"))
        self.assertTrue(self.world_spec.is_zone_restricted("surgery_prep"))
        self.assertFalse(self.world_spec.is_zone_restricted("ED1"))
        self.assertFalse(self.world_spec.is_zone_restricted("staff_lounge"))

    def test_can_executor_move(self):
        """Test can_executor_move."""
        self.assertTrue(self.world_spec.can_executor_move("NavigationRobot"))
        self.assertFalse(self.world_spec.can_executor_move("InformationDisplayRobot"))

    def test_get_max_room_capacity(self):
        """Test get_max_room_capacity."""
        self.assertEqual(self.world_spec.get_max_room_capacity("staff_lounge"), 5)
        self.assertEqual(self.world_spec.get_max_room_capacity("ED1"), 3)  # default
        self.assertEqual(self.world_spec.get_max_room_capacity("unknown_room"), 3)  # default

    def test_has_privacy_restrictions(self):
        """Test has_privacy_restrictions."""
        self.assertTrue(self.world_spec.has_privacy_restrictions("ICU"))
        self.assertFalse(self.world_spec.has_privacy_restrictions("ED1"))

    def test_get_allowed_tools(self):
        """Test get_allowed_tools."""
        tools = self.world_spec.get_allowed_tools("NavigationRobot")
        self.assertEqual(len(tools), 3)
        self.assertIn("move", tools)
        self.assertIn("wait", tools)
        self.assertIn("escort", tools)

    def test_get_allowed_tools_unknown_executor(self):
        """Test get_allowed_tools with unknown executor."""
        tools = self.world_spec.get_allowed_tools("UnknownRobot")
        self.assertEqual(len(tools), 0)

    def test_to_dict(self):
        """Test to_dict serialization."""
        data = self.world_spec.to_dict()
        self.assertIn("allowed_tools_per_executor", data)
        self.assertIn("rooms", data)
        self.assertIn("hard_constraints", data)
        self.assertEqual(len(data["rooms"]), 7)

    def test_from_dict(self):
        """Test from_dict deserialization."""
        data = self.world_spec.to_dict()
        new_spec = WorldSpec.from_dict(data)
        self.assertEqual(len(new_spec.rooms), len(self.world_spec.rooms))
        self.assertEqual(
            len(new_spec.allowed_tools_per_executor),
            len(self.world_spec.allowed_tools_per_executor)
        )


if __name__ == '__main__':
    unittest.main()
