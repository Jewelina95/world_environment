"""
Unit tests for WorldState component.
"""

import unittest
import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from world_state import (
    WorldState, RobotState, HCWState, RoomOccupancy, WorkflowProgress
)


class TestRobotState(unittest.TestCase):
    """Test cases for RobotState class."""

    def test_initialization(self):
        """Test RobotState initialization."""
        robot = RobotState(location="ED1", status="idle")
        self.assertEqual(robot.location, "ED1")
        self.assertEqual(robot.status, "idle")
        self.assertEqual(robot.orientation, {})

    def test_to_dict(self):
        """Test RobotState to_dict."""
        robot = RobotState(location="ED1", status="active", orientation={"angle": 90})
        data = robot.to_dict()
        self.assertEqual(data["location"], "ED1")
        self.assertEqual(data["status"], "active")
        self.assertEqual(data["orientation"]["angle"], 90)


class TestHCWState(unittest.TestCase):
    """Test cases for HCWState class."""

    def test_initialization(self):
        """Test HCWState initialization."""
        hcw = HCWState(
            location="staff_lounge",
            engagement_state="available",
            fatigue_level=0.3,
            onboarding_progress=0.5
        )
        self.assertEqual(hcw.location, "staff_lounge")
        self.assertEqual(hcw.engagement_state, "available")
        self.assertEqual(hcw.fatigue_level, 0.3)
        self.assertEqual(hcw.onboarding_progress, 0.5)

    def test_fatigue_level_clamping(self):
        """Test fatigue_level is clamped to [0.0, 1.0]."""
        hcw = HCWState(
            location="ED1",
            engagement_state="busy",
            fatigue_level=1.5,  # Invalid, should be clamped
            onboarding_progress=0.0
        )
        self.assertEqual(hcw.fatigue_level, 1.0)

        hcw2 = HCWState(
            location="ED1",
            engagement_state="busy",
            fatigue_level=-0.5,  # Invalid, should be clamped
            onboarding_progress=0.0
        )
        self.assertEqual(hcw2.fatigue_level, 0.0)


class TestRoomOccupancy(unittest.TestCase):
    """Test cases for RoomOccupancy class."""

    def test_initialization(self):
        """Test RoomOccupancy initialization."""
        occupancy = RoomOccupancy(
            current_occupants=["robot1", "hcw1"],
            capacity_used=2
        )
        self.assertEqual(len(occupancy.current_occupants), 2)
        self.assertEqual(occupancy.capacity_used, 2)

    def test_capacity_sync(self):
        """Test capacity_used syncs with occupants."""
        occupancy = RoomOccupancy(
            current_occupants=["robot1", "hcw1"],
            capacity_used=5  # Mismatch, should be corrected
        )
        self.assertEqual(occupancy.capacity_used, 2)


class TestWorldState(unittest.TestCase):
    """Test cases for WorldState class."""

    def setUp(self):
        """Set up test fixtures."""
        self.robot_states = {
            "robot1": RobotState(location="ED1", status="idle"),
            "robot2": RobotState(location="staff_lounge", status="active")
        }

        self.hcw_states = {
            "hcw1": HCWState(
                location="ED1",
                engagement_state="available",
                fatigue_level=0.2,
                onboarding_progress=0.3
            )
        }

        self.resource_availability = {
            "masks": 100,
            "gloves": 200,
            "tablets": 10
        }

        self.room_occupancy = {
            "ED1": RoomOccupancy(
                current_occupants=["robot1", "hcw1"],
                capacity_used=2
            )
        }

        self.world_state = WorldState(
            robot_states=self.robot_states,
            hcw_states=self.hcw_states,
            resource_availability=self.resource_availability,
            room_occupancy=self.room_occupancy
        )

    def test_initialization(self):
        """Test WorldState initialization."""
        self.assertEqual(len(self.world_state.robot_states), 2)
        self.assertEqual(len(self.world_state.hcw_states), 1)
        self.assertEqual(len(self.world_state.resource_availability), 3)

    def test_is_room_available(self):
        """Test is_room_available."""
        # Room with space
        self.assertTrue(
            self.world_state.is_room_available("ED1", "new_agent", max_capacity=5)
        )

        # Room at capacity
        self.assertFalse(
            self.world_state.is_room_available("ED1", "new_agent", max_capacity=2)
        )

        # Agent already in room
        self.assertTrue(
            self.world_state.is_room_available("ED1", "robot1", max_capacity=2)
        )

        # Room not yet tracked
        self.assertTrue(
            self.world_state.is_room_available("ED2", "agent", max_capacity=3)
        )

    def test_can_interact_with_hcw(self):
        """Test can_interact_with_hcw."""
        # Same location and available
        self.assertTrue(
            self.world_state.can_interact_with_hcw("hcw1", "robot1")
        )

        # Different location
        self.assertFalse(
            self.world_state.can_interact_with_hcw("hcw1", "robot2")
        )

        # HCW not available
        self.world_state.hcw_states["hcw1"].engagement_state = "busy"
        self.assertFalse(
            self.world_state.can_interact_with_hcw("hcw1", "robot1")
        )

    def test_get_available_resources(self):
        """Test get_available_resources."""
        self.assertEqual(self.world_state.get_available_resources("masks"), 100)
        self.assertEqual(self.world_state.get_available_resources("gloves"), 200)
        self.assertEqual(self.world_state.get_available_resources("unknown"), 0)

    def test_get_workflow_status(self):
        """Test get_workflow_status."""
        status = self.world_state.get_workflow_status()
        self.assertIn("safety_briefing_done", status)
        self.assertIn("orientation_done", status)
        self.assertIn("overall_progress", status)
        self.assertIn("current_phase", status)

    def test_get_robot_location(self):
        """Test get_robot_location."""
        self.assertEqual(self.world_state.get_robot_location("robot1"), "ED1")
        self.assertEqual(self.world_state.get_robot_location("robot2"), "staff_lounge")
        self.assertIsNone(self.world_state.get_robot_location("unknown_robot"))

    def test_get_hcw_location(self):
        """Test get_hcw_location."""
        self.assertEqual(self.world_state.get_hcw_location("hcw1"), "ED1")
        self.assertIsNone(self.world_state.get_hcw_location("unknown_hcw"))

    def test_get_room_occupants(self):
        """Test get_room_occupants."""
        occupants = self.world_state.get_room_occupants("ED1")
        self.assertEqual(len(occupants), 2)
        self.assertIn("robot1", occupants)
        self.assertIn("hcw1", occupants)

        # Empty room
        empty = self.world_state.get_room_occupants("ED2")
        self.assertEqual(len(empty), 0)

    def test_copy(self):
        """Test deep copy."""
        copy = self.world_state.copy()
        self.assertEqual(len(copy.robot_states), len(self.world_state.robot_states))
        self.assertIsNot(copy, self.world_state)
        self.assertIsNot(copy.robot_states, self.world_state.robot_states)

    def test_to_dict(self):
        """Test to_dict serialization."""
        data = self.world_state.to_dict()
        self.assertIn("robot_states", data)
        self.assertIn("hcw_states", data)
        self.assertIn("resource_availability", data)
        self.assertIn("room_occupancy", data)
        self.assertIn("workflow_progress", data)

    def test_from_dict(self):
        """Test from_dict deserialization."""
        data = self.world_state.to_dict()
        new_state = WorldState.from_dict(data)
        self.assertEqual(len(new_state.robot_states), len(self.world_state.robot_states))
        self.assertEqual(len(new_state.hcw_states), len(self.world_state.hcw_states))


if __name__ == '__main__':
    unittest.main()
