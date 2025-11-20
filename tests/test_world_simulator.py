"""
Unit tests for WorldSimulator component.
"""

import unittest
import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from world_spec import WorldSpec
from world_state import WorldState, RobotState, HCWState, RoomOccupancy
from world_simulator import WorldSimulator


class TestWorldSimulator(unittest.TestCase):
    """Test cases for WorldSimulator class."""

    def setUp(self):
        """Set up test fixtures."""
        # Create world spec
        self.world_spec = WorldSpec(
            allowed_tools_per_executor={
                "NavigationRobot": ["move", "wait", "escort"],
                "InformationCollectionRobot": ["ask_question", "collect_data"],
                "InformationDisplayRobot": ["show_content", "display_map"]
            },
            rooms=["ED1", "ED2", "ED3", "staff_lounge", "orientation_room"],
            hard_constraints={
                "restricted_zones": [],
                "immobile_executors": ["InformationDisplayRobot"],
                "max_room_capacity": {"default": 3, "staff_lounge": 5},
                "privacy_restrictions": {}
            }
        )

        # Create initial world state
        self.world_state = WorldState(
            robot_states={
                "NavigationRobot": RobotState(location="staff_lounge", status="idle"),
                "InformationCollectionRobot": RobotState(location="ED1", status="idle"),
                "InformationDisplayRobot": RobotState(location="orientation_room", status="idle")
            },
            hcw_states={
                "hcw1": HCWState(
                    location="staff_lounge",
                    engagement_state="available",
                    fatigue_level=0.0,
                    onboarding_progress=0.0
                )
            },
            resource_availability={"masks": 100, "tablets": 10},
            room_occupancy={
                "staff_lounge": RoomOccupancy(
                    current_occupants=["NavigationRobot", "hcw1"],
                    capacity_used=2
                ),
                "ED1": RoomOccupancy(
                    current_occupants=["InformationCollectionRobot"],
                    capacity_used=1
                ),
                "orientation_room": RoomOccupancy(
                    current_occupants=["InformationDisplayRobot"],
                    capacity_used=1
                )
            }
        )

        self.simulator = WorldSimulator()

    def test_initialization(self):
        """Test WorldSimulator initialization."""
        self.assertIsNotNone(self.simulator)

    def test_step_with_move_action(self):
        """Test step with move action."""
        actions = {
            "NavigationRobot": {
                "action": "move",
                "params": {"target_room": "ED1"}
            }
        }

        result = self.simulator.step(actions, self.world_spec, self.world_state)

        self.assertIn("new_world_state", result)
        self.assertIn("notes", result)

        new_state = result["new_world_state"]
        self.assertEqual(new_state.robot_states["NavigationRobot"].location, "ED1")

        # Check room occupancy updated
        self.assertIn("NavigationRobot", new_state.room_occupancy["ED1"].current_occupants)
        self.assertNotIn("NavigationRobot", new_state.room_occupancy["staff_lounge"].current_occupants)

    def test_step_with_wait_action(self):
        """Test step with wait action."""
        actions = {
            "NavigationRobot": {
                "action": "wait",
                "params": {"duration": 5}
            }
        }

        result = self.simulator.step(actions, self.world_spec, self.world_state)

        new_state = result["new_world_state"]
        self.assertEqual(new_state.robot_states["NavigationRobot"].status, "idle")

    def test_step_with_escort_action(self):
        """Test step with escort action."""
        actions = {
            "NavigationRobot": {
                "action": "escort",
                "params": {"hcw_id": "hcw1", "target_room": "ED1"}
            }
        }

        result = self.simulator.step(actions, self.world_spec, self.world_state)

        new_state = result["new_world_state"]
        self.assertEqual(new_state.robot_states["NavigationRobot"].location, "ED1")
        self.assertEqual(new_state.hcw_states["hcw1"].location, "ED1")
        self.assertEqual(new_state.hcw_states["hcw1"].engagement_state, "in_session")

    def test_step_with_ask_question_action(self):
        """Test step with ask_question action."""
        # Move InformationCollectionRobot to same location as hcw1
        self.world_state.robot_states["InformationCollectionRobot"].location = "staff_lounge"
        self.world_state.room_occupancy["staff_lounge"].current_occupants.append("InformationCollectionRobot")

        actions = {
            "InformationCollectionRobot": {
                "action": "ask_question",
                "params": {"hcw_id": "hcw1", "question": "How are you feeling?"}
            }
        }

        result = self.simulator.step(actions, self.world_spec, self.world_state)

        new_state = result["new_world_state"]
        self.assertEqual(new_state.robot_states["InformationCollectionRobot"].status, "engaged")
        self.assertEqual(new_state.hcw_states["hcw1"].engagement_state, "in_session")

    def test_step_with_collect_data_action(self):
        """Test step with collect_data action."""
        # Move InformationCollectionRobot to same location as hcw1
        self.world_state.robot_states["InformationCollectionRobot"].location = "staff_lounge"

        actions = {
            "InformationCollectionRobot": {
                "action": "collect_data",
                "params": {"hcw_id": "hcw1", "data_type": "onboarding_progress"}
            }
        }

        result = self.simulator.step(actions, self.world_spec, self.world_state)

        new_state = result["new_world_state"]
        # Onboarding progress should have increased
        self.assertGreater(
            new_state.hcw_states["hcw1"].onboarding_progress,
            self.world_state.hcw_states["hcw1"].onboarding_progress
        )

    def test_step_with_show_content_action(self):
        """Test step with show_content action."""
        actions = {
            "InformationDisplayRobot": {
                "action": "show_content",
                "params": {"content_type": "safety_briefing"}
            }
        }

        result = self.simulator.step(actions, self.world_spec, self.world_state)

        new_state = result["new_world_state"]
        self.assertTrue(new_state.workflow_progress.safety_briefing_done)
        self.assertGreater(new_state.workflow_progress.overall_progress, 0.0)

    def test_step_with_display_map_action(self):
        """Test step with display_map action."""
        actions = {
            "InformationDisplayRobot": {
                "action": "display_map",
                "params": {"map_type": "ed_layout"}
            }
        }

        result = self.simulator.step(actions, self.world_spec, self.world_state)

        new_state = result["new_world_state"]
        self.assertTrue(new_state.workflow_progress.orientation_done)

    def test_step_with_multiple_actions(self):
        """Test step with multiple simultaneous actions."""
        actions = {
            "NavigationRobot": {
                "action": "move",
                "params": {"target_room": "ED2"}
            },
            "InformationCollectionRobot": {
                "action": "wait",
                "params": {"duration": 1}
            }
        }

        result = self.simulator.step(actions, self.world_spec, self.world_state)

        new_state = result["new_world_state"]
        self.assertEqual(new_state.robot_states["NavigationRobot"].location, "ED2")
        self.assertEqual(new_state.robot_states["InformationCollectionRobot"].status, "idle")

    def test_step_with_invalid_action(self):
        """Test step with invalid action type."""
        actions = {
            "NavigationRobot": {
                "action": "unknown_action",
                "params": {}
            }
        }

        result = self.simulator.step(actions, self.world_spec, self.world_state)
        # Should not crash, just log warning
        self.assertIn("new_world_state", result)
        self.assertIn("notes", result)

    def test_step_immutable_original_state(self):
        """Test that step doesn't modify the original state."""
        original_location = self.world_state.robot_states["NavigationRobot"].location

        actions = {
            "NavigationRobot": {
                "action": "move",
                "params": {"target_room": "ED1"}
            }
        }

        result = self.simulator.step(actions, self.world_spec, self.world_state)

        # Original state should be unchanged
        self.assertEqual(
            self.world_state.robot_states["NavigationRobot"].location,
            original_location
        )

        # New state should be changed
        self.assertEqual(
            result["new_world_state"].robot_states["NavigationRobot"].location,
            "ED1"
        )


if __name__ == '__main__':
    unittest.main()
