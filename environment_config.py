"""
EnvironmentConfig - Configuration and Initialization
Configuration for initializing WorldSpec and WorldState with sensible defaults.
"""

import json
from pathlib import Path
from typing import Dict, List, Optional

from world_spec import WorldSpec
from world_state import WorldState, RobotState, HCWState, RoomOccupancy, WorkflowProgress
from trace_logger import logger, trace_function


class EnvironmentConfig:
    """
    Configuration for initializing WorldSpec and WorldState.

    Provides default hospital layout, resources, and workflow configuration,
    as well as functions to load custom configurations from files.
    """

    # Default Hospital Layout
    DEFAULT_ED_ROOMS = [f"ED{i}" for i in range(1, 16)]  # ED1 through ED15
    DEFAULT_SUPPORT_AREAS = ["staff_lounge", "break_room", "supply_room", "orientation_room"]
    DEFAULT_RESTRICTED_AREAS = ["ICU", "surgery_prep", "admin_office"]

    # Default Executor Tool Permissions
    DEFAULT_EXECUTOR_TOOLS = {
        "NavigationRobot": ["move", "wait", "escort"],
        "InformationCollectionRobot": ["ask_question", "collect_data"],
        "InformationDisplayRobot": ["show_content", "display_map"]
    }

    # Default Resources
    DEFAULT_RESOURCES = {
        # PPE Items
        "masks": 100,
        "gloves": 200,
        "gowns": 50,
        # Equipment
        "tablets": 10,
        "badges": 25,
        "clipboards": 15,
        # Information Materials
        "maps": 50,
        "checklists": 30,
        "protocols": 20
    }

    # Default Room Capacities
    DEFAULT_ROOM_CAPACITY = {
        "default": 3,
        "staff_lounge": 5,
        "break_room": 4,
        "orientation_room": 10,
        "supply_room": 2
    }

    # Default Privacy Restrictions
    DEFAULT_PRIVACY_RESTRICTIONS = {
        "ICU": {"recording": False, "visitor_limit": 1},
        "admin_office": {"recording": False, "public_access": False}
    }

    def __init__(self):
        """Initialize the environment configuration."""
        logger.info("EnvironmentConfig initialized")

    @trace_function
    def create_default_world_spec(self) -> WorldSpec:
        """
        Create a WorldSpec with default hospital configuration.

        Returns:
            WorldSpec: Configured world specification
        """
        logger.info("Creating default WorldSpec")

        # Combine all rooms
        all_rooms = (
            self.DEFAULT_ED_ROOMS +
            self.DEFAULT_SUPPORT_AREAS +
            self.DEFAULT_RESTRICTED_AREAS
        )

        # Create hard constraints
        hard_constraints = {
            "restricted_zones": self.DEFAULT_RESTRICTED_AREAS.copy(),
            "immobile_executors": ["InformationDisplayRobot"],
            "max_room_capacity": self.DEFAULT_ROOM_CAPACITY.copy(),
            "privacy_restrictions": self.DEFAULT_PRIVACY_RESTRICTIONS.copy()
        }

        world_spec = WorldSpec(
            allowed_tools_per_executor=self.DEFAULT_EXECUTOR_TOOLS.copy(),
            rooms=all_rooms,
            hard_constraints=hard_constraints
        )

        logger.info("Default WorldSpec created", data={
            "num_rooms": len(all_rooms),
            "num_executor_types": len(self.DEFAULT_EXECUTOR_TOOLS),
            "num_restricted_zones": len(self.DEFAULT_RESTRICTED_AREAS)
        })

        return world_spec

    @trace_function
    def create_initial_world_state(self,
                                   robot_configs: Optional[List[Dict]] = None,
                                   hcw_configs: Optional[List[Dict]] = None) -> WorldState:
        """
        Create an initial WorldState with default or custom configuration.

        Args:
            robot_configs: Optional list of robot configurations
                          Format: [{"id": "robot1", "type": "NavigationRobot", "location": "ED1"}, ...]
            hcw_configs: Optional list of HCW configurations
                        Format: [{"id": "hcw1", "location": "staff_lounge"}, ...]

        Returns:
            WorldState: Initialized world state
        """
        logger.info("Creating initial WorldState", data={
            "num_robots": len(robot_configs) if robot_configs else 0,
            "num_hcws": len(hcw_configs) if hcw_configs else 0
        })

        # Initialize robot states
        robot_states = {}
        if robot_configs:
            for robot_config in robot_configs:
                robot_id = robot_config.get("id")
                location = robot_config.get("location", "staff_lounge")

                robot_states[robot_id] = RobotState(
                    location=location,
                    status="idle",
                    orientation={}
                )
        else:
            # Create default robots if none specified
            robot_states = {
                "NavigationRobot": RobotState(
                    location="staff_lounge",
                    status="idle",
                    orientation={}
                ),
                "InformationCollectionRobot": RobotState(
                    location="orientation_room",
                    status="idle",
                    orientation={}
                ),
                "InformationDisplayRobot": RobotState(
                    location="orientation_room",
                    status="idle",
                    orientation={}
                )
            }

        # Initialize HCW states
        hcw_states = {}
        if hcw_configs:
            for hcw_config in hcw_configs:
                hcw_id = hcw_config.get("id")
                location = hcw_config.get("location", "staff_lounge")

                hcw_states[hcw_id] = HCWState(
                    location=location,
                    engagement_state="available",
                    fatigue_level=0.0,
                    onboarding_progress=0.0
                )
        else:
            # Create default HCW if none specified
            hcw_states = {
                "HCW_001": HCWState(
                    location="staff_lounge",
                    engagement_state="available",
                    fatigue_level=0.0,
                    onboarding_progress=0.0
                )
            }

        # Initialize room occupancy based on agent locations
        room_occupancy = {}
        for robot_id, robot_state in robot_states.items():
            location = robot_state.location
            if location not in room_occupancy:
                room_occupancy[location] = RoomOccupancy()
            room_occupancy[location].current_occupants.append(robot_id)
            room_occupancy[location].capacity_used += 1

        for hcw_id, hcw_state in hcw_states.items():
            location = hcw_state.location
            if location not in room_occupancy:
                room_occupancy[location] = RoomOccupancy()
            room_occupancy[location].current_occupants.append(hcw_id)
            room_occupancy[location].capacity_used += 1

        # Initialize workflow progress
        workflow_progress = WorkflowProgress(
            safety_briefing_done=False,
            orientation_done=False,
            overall_progress=0.0,
            current_phase="initialization"
        )

        world_state = WorldState(
            robot_states=robot_states,
            hcw_states=hcw_states,
            resource_availability=self.DEFAULT_RESOURCES.copy(),
            room_occupancy=room_occupancy,
            workflow_progress=workflow_progress
        )

        logger.info("Initial WorldState created successfully")

        return world_state

    @trace_function
    def load_config_from_file(self, config_path: str) -> Dict:
        """
        Load configuration from a JSON file.

        Args:
            config_path: Path to the configuration file

        Returns:
            Dict: Configuration dictionary

        Raises:
            FileNotFoundError: If config file doesn't exist
            json.JSONDecodeError: If config file is not valid JSON
        """
        logger.info(f"Loading configuration from file: {config_path}")

        path = Path(config_path)

        if not path.exists():
            error_msg = f"Configuration file not found: {config_path}"
            logger.error(error_msg)
            raise FileNotFoundError(error_msg)

        try:
            with open(path, 'r') as f:
                config = json.load(f)

            logger.info("Configuration loaded successfully", data={
                "file": config_path,
                "keys": list(config.keys())
            })

            return config

        except json.JSONDecodeError as e:
            logger.error(f"Invalid JSON in configuration file: {config_path}", error=e)
            raise

    @trace_function
    def save_config_to_file(self, config: Dict, config_path: str):
        """
        Save configuration to a JSON file.

        Args:
            config: Configuration dictionary
            config_path: Path to save the configuration file
        """
        logger.info(f"Saving configuration to file: {config_path}")

        path = Path(config_path)

        # Create parent directories if they don't exist
        path.parent.mkdir(parents=True, exist_ok=True)

        try:
            with open(path, 'w') as f:
                json.dump(config, f, indent=2)

            logger.info("Configuration saved successfully", data={
                "file": config_path
            })

        except Exception as e:
            logger.error(f"Failed to save configuration to {config_path}", error=e)
            raise

    @trace_function
    def create_world_spec_from_config(self, config: Dict) -> WorldSpec:
        """
        Create a WorldSpec from a configuration dictionary.

        Args:
            config: Configuration dictionary with optional keys:
                   - allowed_tools_per_executor
                   - rooms
                   - hard_constraints

        Returns:
            WorldSpec: Configured world specification
        """
        logger.info("Creating WorldSpec from custom configuration")

        # Use provided config or defaults
        allowed_tools = config.get(
            "allowed_tools_per_executor",
            self.DEFAULT_EXECUTOR_TOOLS
        )

        rooms = config.get(
            "rooms",
            self.DEFAULT_ED_ROOMS + self.DEFAULT_SUPPORT_AREAS + self.DEFAULT_RESTRICTED_AREAS
        )

        hard_constraints = config.get(
            "hard_constraints",
            {
                "restricted_zones": self.DEFAULT_RESTRICTED_AREAS,
                "immobile_executors": ["InformationDisplayRobot"],
                "max_room_capacity": self.DEFAULT_ROOM_CAPACITY,
                "privacy_restrictions": self.DEFAULT_PRIVACY_RESTRICTIONS
            }
        )

        world_spec = WorldSpec(
            allowed_tools_per_executor=allowed_tools,
            rooms=rooms,
            hard_constraints=hard_constraints
        )

        logger.info("WorldSpec created from custom configuration")

        return world_spec

    @trace_function
    def create_world_state_from_config(self, config: Dict) -> WorldState:
        """
        Create a WorldState from a configuration dictionary.

        Args:
            config: Configuration dictionary with optional keys:
                   - robots: List of robot configurations
                   - hcws: List of HCW configurations
                   - resources: Resource availability dictionary

        Returns:
            WorldState: Initialized world state
        """
        logger.info("Creating WorldState from custom configuration")

        robot_configs = config.get("robots", None)
        hcw_configs = config.get("hcws", None)

        # Create base state
        world_state = self.create_initial_world_state(
            robot_configs=robot_configs,
            hcw_configs=hcw_configs
        )

        # Override resources if provided
        if "resources" in config:
            world_state.resource_availability = config["resources"].copy()
            logger.info("Resource availability overridden from config")

        logger.info("WorldState created from custom configuration")

        return world_state

    def get_default_workflow_phases(self) -> List[str]:
        """
        Get the default workflow phases for onboarding.

        Returns:
            List[str]: List of workflow phase names
        """
        return [
            "initialization",
            "safety_briefing",
            "ed_tour_and_orientation",
            "equipment_familiarization",
            "protocol_review",
            "supervised_practice",
            "completion"
        ]

    def get_default_workflow_milestones(self) -> Dict[str, float]:
        """
        Get default workflow milestones with progress percentages.

        Returns:
            Dict[str, float]: Mapping of milestone names to progress percentages
        """
        return {
            "safety_briefing": 0.2,
            "ed_orientation": 0.4,
            "equipment_training": 0.6,
            "protocol_review": 0.8,
            "supervised_practice": 0.9,
            "completion": 1.0
        }
