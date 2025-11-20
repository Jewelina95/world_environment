"""
WorldSpec - Static World Specification
Defines immutable constraints and properties that never change during simulation.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Set, Optional
from trace_logger import logger, trace_function


@dataclass
class WorldSpec:
    """
    Static, immutable properties that never change during simulation.

    This class defines the fundamental constraints and rules of the world,
    including allowed tools per executor, valid rooms, and hard constraints.
    """

    # Tool permissions per executor type
    allowed_tools_per_executor: Dict[str, List[str]] = field(default_factory=dict)

    # Valid room names in the environment
    rooms: List[str] = field(default_factory=list)

    # Hard constraints that cannot be violated
    hard_constraints: Dict[str, any] = field(default_factory=dict)

    def __post_init__(self):
        """Initialize and validate the world specification."""
        logger.info("WorldSpec initialization started", data={
            "num_executor_types": len(self.allowed_tools_per_executor),
            "num_rooms": len(self.rooms),
            "constraints": list(self.hard_constraints.keys())
        })

        self._validate_spec()

        logger.info("WorldSpec initialization completed successfully")

    def _validate_spec(self):
        """Validate the world specification for consistency."""
        logger.debug("Validating WorldSpec")

        # Validate allowed_tools_per_executor
        if not self.allowed_tools_per_executor:
            logger.warning("No executor tools defined in WorldSpec")

        for executor_id, tools in self.allowed_tools_per_executor.items():
            if not tools:
                logger.warning(f"Executor {executor_id} has no allowed tools",
                             data={"executor_id": executor_id})
            if not isinstance(tools, list):
                error_msg = f"Tools for {executor_id} must be a list, got {type(tools)}"
                logger.error(error_msg)
                raise ValueError(error_msg)

        # Validate rooms
        if not self.rooms:
            logger.warning("No rooms defined in WorldSpec")

        # Check for duplicate rooms
        room_set = set(self.rooms)
        if len(room_set) != len(self.rooms):
            duplicates = [r for r in self.rooms if self.rooms.count(r) > 1]
            logger.warning("Duplicate rooms found in WorldSpec",
                         data={"duplicates": list(set(duplicates))})

        # Validate hard_constraints structure
        expected_constraints = [
            "restricted_zones",
            "immobile_executors",
            "max_room_capacity",
            "privacy_restrictions"
        ]

        for constraint in expected_constraints:
            if constraint not in self.hard_constraints:
                logger.warning(f"Missing expected constraint: {constraint}")

        # Validate restricted zones are valid rooms
        restricted_zones = self.hard_constraints.get("restricted_zones", [])
        for zone in restricted_zones:
            if zone not in self.rooms:
                logger.warning(f"Restricted zone '{zone}' not in rooms list",
                             data={"zone": zone})

        logger.debug("WorldSpec validation completed")

    @trace_function
    def is_tool_allowed(self, executor_id: str, tool_name: str) -> bool:
        """
        Check if a tool is allowed for a specific executor.

        Args:
            executor_id: The ID of the executor
            tool_name: The name of the tool to check

        Returns:
            bool: True if the tool is allowed, False otherwise
        """
        if executor_id not in self.allowed_tools_per_executor:
            logger.validation_error(
                "is_tool_allowed",
                {"executor_id": executor_id, "tool_name": tool_name},
                f"Executor {executor_id} not found in allowed_tools_per_executor"
            )
            return False

        allowed_tools = self.allowed_tools_per_executor[executor_id]
        is_allowed = tool_name in allowed_tools

        if not is_allowed:
            logger.validation_error(
                "is_tool_allowed",
                {"executor_id": executor_id, "tool_name": tool_name},
                f"Tool {tool_name} not in allowed list: {allowed_tools}"
            )
        else:
            logger.debug(f"Tool {tool_name} is allowed for {executor_id}")

        return is_allowed

    @trace_function
    def is_room_valid(self, room_name: str) -> bool:
        """
        Check if a room name is valid in this world.

        Args:
            room_name: The name of the room to check

        Returns:
            bool: True if the room is valid, False otherwise
        """
        is_valid = room_name in self.rooms

        if not is_valid:
            logger.validation_error(
                "is_room_valid",
                room_name,
                f"Room {room_name} not in valid rooms list"
            )
        else:
            logger.debug(f"Room {room_name} is valid")

        return is_valid

    @trace_function
    def is_zone_restricted(self, room_name: str) -> bool:
        """
        Check if a room/zone is restricted.

        Args:
            room_name: The name of the room to check

        Returns:
            bool: True if the zone is restricted, False otherwise
        """
        restricted_zones = self.hard_constraints.get("restricted_zones", [])
        is_restricted = room_name in restricted_zones

        if is_restricted:
            logger.debug(f"Zone {room_name} is restricted")

        return is_restricted

    @trace_function
    def can_executor_move(self, executor_id: str) -> bool:
        """
        Check if an executor is allowed to move (not immobile).

        Args:
            executor_id: The ID of the executor

        Returns:
            bool: True if the executor can move, False if immobile
        """
        immobile_executors = self.hard_constraints.get("immobile_executors", [])
        can_move = executor_id not in immobile_executors

        if not can_move:
            logger.debug(f"Executor {executor_id} is immobile")

        return can_move

    @trace_function
    def get_max_room_capacity(self, room_name: str) -> int:
        """
        Get the maximum capacity for a specific room.

        Args:
            room_name: The name of the room

        Returns:
            int: Maximum capacity for the room
        """
        max_room_capacity = self.hard_constraints.get("max_room_capacity", {})

        # Check for room-specific capacity
        if room_name in max_room_capacity:
            capacity = max_room_capacity[room_name]
            logger.debug(f"Room {room_name} has specific capacity: {capacity}")
            return capacity

        # Use default capacity
        default_capacity = max_room_capacity.get("default", 3)
        logger.debug(f"Room {room_name} using default capacity: {default_capacity}")
        return default_capacity

    @trace_function
    def has_privacy_restrictions(self, room_name: str) -> bool:
        """
        Check if a room has privacy restrictions.

        Args:
            room_name: The name of the room

        Returns:
            bool: True if room has privacy restrictions
        """
        privacy_restrictions = self.hard_constraints.get("privacy_restrictions", {})
        has_restrictions = room_name in privacy_restrictions

        if has_restrictions:
            logger.debug(f"Room {room_name} has privacy restrictions",
                       data={"restrictions": privacy_restrictions.get(room_name)})

        return has_restrictions

    def get_allowed_tools(self, executor_id: str) -> List[str]:
        """
        Get the list of allowed tools for an executor.

        Args:
            executor_id: The ID of the executor

        Returns:
            List[str]: List of allowed tool names (empty if executor not found)
        """
        return self.allowed_tools_per_executor.get(executor_id, [])

    def to_dict(self) -> Dict:
        """
        Convert the WorldSpec to a dictionary for serialization.

        Returns:
            Dict: Dictionary representation of the WorldSpec
        """
        return {
            "allowed_tools_per_executor": self.allowed_tools_per_executor,
            "rooms": self.rooms,
            "hard_constraints": self.hard_constraints
        }

    @staticmethod
    def from_dict(data: Dict) -> 'WorldSpec':
        """
        Create a WorldSpec from a dictionary.

        Args:
            data: Dictionary containing WorldSpec data

        Returns:
            WorldSpec: New WorldSpec instance
        """
        logger.info("Creating WorldSpec from dictionary")
        return WorldSpec(
            allowed_tools_per_executor=data.get("allowed_tools_per_executor", {}),
            rooms=data.get("rooms", []),
            hard_constraints=data.get("hard_constraints", {})
        )
