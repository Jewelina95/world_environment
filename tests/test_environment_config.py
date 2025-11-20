"""
Unit tests for EnvironmentConfig component.
"""

import unittest
import json
import sys
from pathlib import Path
import tempfile
import os

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from environment_config import EnvironmentConfig
from world_spec import WorldSpec
from world_state import WorldState


class TestEnvironmentConfig(unittest.TestCase):
    """Test cases for EnvironmentConfig class."""

    def setUp(self):
        """Set up test fixtures."""
        self.config = EnvironmentConfig()

    def test_initialization(self):
        """Test EnvironmentConfig initialization."""
        self.assertIsNotNone(self.config)

    def test_create_default_world_spec(self):
        """Test creating default WorldSpec."""
        world_spec = self.config.create_default_world_spec()

        self.assertIsInstance(world_spec, WorldSpec)
        self.assertGreater(len(world_spec.rooms), 0)
        self.assertIn("NavigationRobot", world_spec.allowed_tools_per_executor)
        self.assertIn("ED1", world_spec.rooms)
        self.assertIn("staff_lounge", world_spec.rooms)

    def test_create_initial_world_state_default(self):
        """Test creating initial WorldState with defaults."""
        world_state = self.config.create_initial_world_state()

        self.assertIsInstance(world_state, WorldState)
        self.assertGreater(len(world_state.robot_states), 0)
        self.assertGreater(len(world_state.hcw_states), 0)
        self.assertGreater(len(world_state.resource_availability), 0)

    def test_create_initial_world_state_custom_robots(self):
        """Test creating WorldState with custom robot configurations."""
        robot_configs = [
            {"id": "robot1", "type": "NavigationRobot", "location": "ED1"},
            {"id": "robot2", "type": "InformationCollectionRobot", "location": "ED2"}
        ]

        world_state = self.config.create_initial_world_state(robot_configs=robot_configs)

        self.assertEqual(len(world_state.robot_states), 2)
        self.assertIn("robot1", world_state.robot_states)
        self.assertIn("robot2", world_state.robot_states)
        self.assertEqual(world_state.robot_states["robot1"].location, "ED1")

    def test_create_initial_world_state_custom_hcws(self):
        """Test creating WorldState with custom HCW configurations."""
        hcw_configs = [
            {"id": "hcw1", "location": "staff_lounge"},
            {"id": "hcw2", "location": "ED1"}
        ]

        world_state = self.config.create_initial_world_state(hcw_configs=hcw_configs)

        self.assertEqual(len(world_state.hcw_states), 2)
        self.assertIn("hcw1", world_state.hcw_states)
        self.assertIn("hcw2", world_state.hcw_states)
        self.assertEqual(world_state.hcw_states["hcw1"].location, "staff_lounge")

    def test_save_and_load_config(self):
        """Test saving and loading configuration from file."""
        # Create a temporary file
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            temp_path = f.name

        try:
            # Create test config
            test_config = {
                "allowed_tools_per_executor": {
                    "TestRobot": ["test_tool"]
                },
                "rooms": ["TestRoom1", "TestRoom2"],
                "hard_constraints": {}
            }

            # Save config
            self.config.save_config_to_file(test_config, temp_path)

            # Load config
            loaded_config = self.config.load_config_from_file(temp_path)

            self.assertEqual(loaded_config["rooms"], test_config["rooms"])
            self.assertEqual(
                loaded_config["allowed_tools_per_executor"],
                test_config["allowed_tools_per_executor"]
            )

        finally:
            # Clean up
            if os.path.exists(temp_path):
                os.remove(temp_path)

    def test_load_config_file_not_found(self):
        """Test loading config from non-existent file."""
        with self.assertRaises(FileNotFoundError):
            self.config.load_config_from_file("/nonexistent/path/config.json")

    def test_create_world_spec_from_config(self):
        """Test creating WorldSpec from configuration."""
        custom_config = {
            "allowed_tools_per_executor": {
                "CustomRobot": ["custom_tool"]
            },
            "rooms": ["CustomRoom1", "CustomRoom2"],
            "hard_constraints": {
                "restricted_zones": ["CustomRoom1"],
                "immobile_executors": [],
                "max_room_capacity": {"default": 5},
                "privacy_restrictions": {}
            }
        }

        world_spec = self.config.create_world_spec_from_config(custom_config)

        self.assertIsInstance(world_spec, WorldSpec)
        self.assertIn("CustomRobot", world_spec.allowed_tools_per_executor)
        self.assertIn("CustomRoom1", world_spec.rooms)
        self.assertIn("CustomRoom1", world_spec.hard_constraints["restricted_zones"])

    def test_create_world_state_from_config(self):
        """Test creating WorldState from configuration."""
        custom_config = {
            "robots": [
                {"id": "custom_robot", "type": "TestRobot", "location": "TestRoom"}
            ],
            "hcws": [
                {"id": "custom_hcw", "location": "TestRoom"}
            ],
            "resources": {
                "custom_resource": 50
            }
        }

        world_state = self.config.create_world_state_from_config(custom_config)

        self.assertIsInstance(world_state, WorldState)
        self.assertIn("custom_robot", world_state.robot_states)
        self.assertIn("custom_hcw", world_state.hcw_states)
        self.assertEqual(world_state.resource_availability["custom_resource"], 50)

    def test_get_default_workflow_phases(self):
        """Test getting default workflow phases."""
        phases = self.config.get_default_workflow_phases()

        self.assertIsInstance(phases, list)
        self.assertGreater(len(phases), 0)
        self.assertIn("initialization", phases)
        self.assertIn("safety_briefing", phases)
        self.assertIn("completion", phases)

    def test_get_default_workflow_milestones(self):
        """Test getting default workflow milestones."""
        milestones = self.config.get_default_workflow_milestones()

        self.assertIsInstance(milestones, dict)
        self.assertGreater(len(milestones), 0)
        self.assertIn("safety_briefing", milestones)
        self.assertIn("completion", milestones)
        self.assertEqual(milestones["completion"], 1.0)

    def test_default_resources(self):
        """Test default resources are properly defined."""
        self.assertIn("masks", EnvironmentConfig.DEFAULT_RESOURCES)
        self.assertIn("gloves", EnvironmentConfig.DEFAULT_RESOURCES)
        self.assertIn("tablets", EnvironmentConfig.DEFAULT_RESOURCES)
        self.assertGreater(EnvironmentConfig.DEFAULT_RESOURCES["masks"], 0)

    def test_default_executor_tools(self):
        """Test default executor tools are properly defined."""
        self.assertIn("NavigationRobot", EnvironmentConfig.DEFAULT_EXECUTOR_TOOLS)
        self.assertIn("InformationCollectionRobot", EnvironmentConfig.DEFAULT_EXECUTOR_TOOLS)
        self.assertIn("InformationDisplayRobot", EnvironmentConfig.DEFAULT_EXECUTOR_TOOLS)

        self.assertIn("move", EnvironmentConfig.DEFAULT_EXECUTOR_TOOLS["NavigationRobot"])
        self.assertIn("ask_question", EnvironmentConfig.DEFAULT_EXECUTOR_TOOLS["InformationCollectionRobot"])
        self.assertIn("show_content", EnvironmentConfig.DEFAULT_EXECUTOR_TOOLS["InformationDisplayRobot"])


if __name__ == '__main__':
    unittest.main()
