"""
WorldState - Dynamic World State
Tracks the evolving environment state that changes as executors interact.
Updated ONLY by WorldSimulator.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set
from copy import deepcopy
from trace_logger import logger, trace_function


@dataclass
class RobotState:
    """State information for a robot executor."""
    location: str
    status: str  # "idle" | "active" | "engaged"
    orientation: Optional[Dict] = field(default_factory=dict)

    def to_dict(self) -> Dict:
        return {
            "location": self.location,
            "status": self.status,
            "orientation": self.orientation
        }


@dataclass
class HCWState:
    """State information for a healthcare worker."""
    location: str
    engagement_state: str  # "available" | "busy" | "in_session"
    fatigue_level: float  # 0.0-1.0
    onboarding_progress: float  # 0.0-1.0

    def __post_init__(self):
        # Validate ranges
        if not 0.0 <= self.fatigue_level <= 1.0:
            logger.warning(f"Invalid fatigue_level: {self.fatigue_level}, clamping to [0.0, 1.0]")
            self.fatigue_level = max(0.0, min(1.0, self.fatigue_level))

        if not 0.0 <= self.onboarding_progress <= 1.0:
            logger.warning(f"Invalid onboarding_progress: {self.onboarding_progress}, clamping to [0.0, 1.0]")
            self.onboarding_progress = max(0.0, min(1.0, self.onboarding_progress))

    def to_dict(self) -> Dict:
        return {
            "location": self.location,
            "engagement_state": self.engagement_state,
            "fatigue_level": self.fatigue_level,
            "onboarding_progress": self.onboarding_progress
        }


@dataclass
class RoomOccupancy:
    """Occupancy information for a room."""
    current_occupants: List[str] = field(default_factory=list)
    capacity_used: int = 0
    environmental_conditions: Dict = field(default_factory=dict)

    def __post_init__(self):
        # Ensure capacity_used matches occupants
        if self.capacity_used != len(self.current_occupants):
            logger.warning(
                f"Capacity mismatch: capacity_used={self.capacity_used}, "
                f"occupants count={len(self.current_occupants)}"
            )
            self.capacity_used = len(self.current_occupants)

    def to_dict(self) -> Dict:
        return {
            "current_occupants": self.current_occupants,
            "capacity_used": self.capacity_used,
            "environmental_conditions": self.environmental_conditions
        }


@dataclass
class WorkflowProgress:
    """Progress tracking for the overall workflow."""
    safety_briefing_done: bool = False
    orientation_done: bool = False
    overall_progress: float = 0.0  # 0.0-1.0
    current_phase: str = "initialization"

    def __post_init__(self):
        # Validate overall_progress range
        if not 0.0 <= self.overall_progress <= 1.0:
            logger.warning(f"Invalid overall_progress: {self.overall_progress}, clamping to [0.0, 1.0]")
            self.overall_progress = max(0.0, min(1.0, self.overall_progress))

    def to_dict(self) -> Dict:
        return {
            "safety_briefing_done": self.safety_briefing_done,
            "orientation_done": self.orientation_done,
            "overall_progress": self.overall_progress,
            "current_phase": self.current_phase
        }


@dataclass
class WorldState:
    """
    Dynamic state that changes as executors interact with environment.
    Updated ONLY by WorldSimulator.

    All modifications to this state must go through the WorldSimulator
    to ensure proper logging and validation.
    """

    # Robot states indexed by executor_id
    robot_states: Dict[str, RobotState] = field(default_factory=dict)

    # Healthcare worker states indexed by hcw_id
    hcw_states: Dict[str, HCWState] = field(default_factory=dict)

    # Resource availability
    resource_availability: Dict[str, int] = field(default_factory=dict)

    # Room occupancy information
    room_occupancy: Dict[str, RoomOccupancy] = field(default_factory=dict)

    # Workflow progress
    workflow_progress: WorkflowProgress = field(default_factory=WorkflowProgress)

    def __post_init__(self):
        """Initialize and validate the world state."""
        logger.info("WorldState initialization started", data={
            "num_robots": len(self.robot_states),
            "num_hcws": len(self.hcw_states),
            "num_rooms": len(self.room_occupancy),
            "resources": list(self.resource_availability.keys())
        })

        self._validate_state()

        logger.info("WorldState initialization completed successfully")

    def _validate_state(self):
        """Validate the world state for consistency."""
        logger.debug("Validating WorldState")

        # Validate robot states
        for robot_id, robot_state in self.robot_states.items():
            if robot_state.status not in ["idle", "active", "engaged"]:
                logger.warning(
                    f"Invalid robot status for {robot_id}: {robot_state.status}",
                    data={"robot_id": robot_id, "status": robot_state.status}
                )

        # Validate HCW states
        for hcw_id, hcw_state in self.hcw_states.items():
            if hcw_state.engagement_state not in ["available", "busy", "in_session"]:
                logger.warning(
                    f"Invalid HCW engagement state for {hcw_id}: {hcw_state.engagement_state}",
                    data={"hcw_id": hcw_id, "engagement_state": hcw_state.engagement_state}
                )

        # Validate resource availability (should be non-negative)
        for resource_type, count in self.resource_availability.items():
            if count < 0:
                logger.warning(
                    f"Negative resource count for {resource_type}: {count}",
                    data={"resource_type": resource_type, "count": count}
                )

        # Validate room occupancy consistency
        for room_name, occupancy in self.room_occupancy.items():
            if occupancy.capacity_used != len(occupancy.current_occupants):
                logger.warning(
                    f"Room {room_name} capacity mismatch",
                    data={
                        "room_name": room_name,
                        "capacity_used": occupancy.capacity_used,
                        "actual_occupants": len(occupancy.current_occupants)
                    }
                )

        logger.debug("WorldState validation completed")

    @trace_function
    def is_room_available(self, room_name: str, agent_id: str, max_capacity: int) -> bool:
        """
        Check if a room is available for an agent to enter.

        Args:
            room_name: The name of the room
            agent_id: The ID of the agent wanting to enter
            max_capacity: Maximum capacity for the room

        Returns:
            bool: True if the room is available, False otherwise
        """
        if room_name not in self.room_occupancy:
            # Room not yet tracked, so it's available
            logger.debug(f"Room {room_name} not yet tracked, available for {agent_id}")
            return True

        occupancy = self.room_occupancy[room_name]

        # Check if agent is already in the room
        if agent_id in occupancy.current_occupants:
            logger.debug(f"Agent {agent_id} already in room {room_name}")
            return True

        # Check capacity
        is_available = occupancy.capacity_used < max_capacity

        if not is_available:
            logger.validation_error(
                "is_room_available",
                {"room_name": room_name, "agent_id": agent_id},
                f"Room at capacity: {occupancy.capacity_used}/{max_capacity}"
            )
        else:
            logger.debug(
                f"Room {room_name} available for {agent_id}",
                data={"current_capacity": occupancy.capacity_used, "max_capacity": max_capacity}
            )

        return is_available

    @trace_function
    def can_interact_with_hcw(self, hcw_id: str, executor_id: str) -> bool:
        """
        Check if an executor can interact with a healthcare worker.

        Args:
            hcw_id: The ID of the healthcare worker
            executor_id: The ID of the executor

        Returns:
            bool: True if interaction is possible, False otherwise
        """
        if hcw_id not in self.hcw_states:
            logger.validation_error(
                "can_interact_with_hcw",
                {"hcw_id": hcw_id, "executor_id": executor_id},
                f"HCW {hcw_id} not found in state"
            )
            return False

        hcw_state = self.hcw_states[hcw_id]

        # HCW must be available
        if hcw_state.engagement_state != "available":
            logger.validation_error(
                "can_interact_with_hcw",
                {"hcw_id": hcw_id, "executor_id": executor_id},
                f"HCW is {hcw_state.engagement_state}, not available"
            )
            return False

        # Check if executor exists
        if executor_id not in self.robot_states:
            logger.validation_error(
                "can_interact_with_hcw",
                {"hcw_id": hcw_id, "executor_id": executor_id},
                f"Executor {executor_id} not found in state"
            )
            return False

        executor_state = self.robot_states[executor_id]

        # Check if in same location
        if executor_state.location != hcw_state.location:
            logger.validation_error(
                "can_interact_with_hcw",
                {"hcw_id": hcw_id, "executor_id": executor_id},
                f"Not in same location: executor at {executor_state.location}, HCW at {hcw_state.location}"
            )
            return False

        logger.debug(f"Interaction possible between {executor_id} and {hcw_id}")
        return True

    @trace_function
    def get_available_resources(self, resource_type: str) -> int:
        """
        Get the count of available resources of a specific type.

        Args:
            resource_type: The type of resource

        Returns:
            int: Number of available resources (0 if type not found)
        """
        count = self.resource_availability.get(resource_type, 0)
        logger.debug(f"Resource {resource_type} count: {count}")
        return count

    @trace_function
    def get_workflow_status(self) -> Dict:
        """
        Get the current workflow status.

        Returns:
            Dict: Dictionary containing workflow status information
        """
        status = self.workflow_progress.to_dict()
        logger.debug("Retrieved workflow status", data=status)
        return status

    def get_robot_location(self, robot_id: str) -> Optional[str]:
        """Get the current location of a robot."""
        if robot_id in self.robot_states:
            return self.robot_states[robot_id].location
        logger.warning(f"Robot {robot_id} not found in state")
        return None

    def get_hcw_location(self, hcw_id: str) -> Optional[str]:
        """Get the current location of an HCW."""
        if hcw_id in self.hcw_states:
            return self.hcw_states[hcw_id].location
        logger.warning(f"HCW {hcw_id} not found in state")
        return None

    def get_room_occupants(self, room_name: str) -> List[str]:
        """Get the list of occupants in a room."""
        if room_name in self.room_occupancy:
            return self.room_occupancy[room_name].current_occupants.copy()
        return []

    def copy(self) -> 'WorldState':
        """
        Create a deep copy of this WorldState.

        Returns:
            WorldState: A new WorldState instance with copied data
        """
        logger.debug("Creating deep copy of WorldState")
        return deepcopy(self)

    def to_dict(self) -> Dict:
        """
        Convert the WorldState to a dictionary for serialization.

        Returns:
            Dict: Dictionary representation of the WorldState
        """
        return {
            "robot_states": {k: v.to_dict() for k, v in self.robot_states.items()},
            "hcw_states": {k: v.to_dict() for k, v in self.hcw_states.items()},
            "resource_availability": self.resource_availability.copy(),
            "room_occupancy": {k: v.to_dict() for k, v in self.room_occupancy.items()},
            "workflow_progress": self.workflow_progress.to_dict()
        }

    @staticmethod
    def from_dict(data: Dict) -> 'WorldState':
        """
        Create a WorldState from a dictionary.

        Args:
            data: Dictionary containing WorldState data

        Returns:
            WorldState: New WorldState instance
        """
        logger.info("Creating WorldState from dictionary")

        # Reconstruct robot states
        robot_states = {}
        for robot_id, robot_data in data.get("robot_states", {}).items():
            robot_states[robot_id] = RobotState(**robot_data)

        # Reconstruct HCW states
        hcw_states = {}
        for hcw_id, hcw_data in data.get("hcw_states", {}).items():
            hcw_states[hcw_id] = HCWState(**hcw_data)

        # Reconstruct room occupancy
        room_occupancy = {}
        for room_name, occupancy_data in data.get("room_occupancy", {}).items():
            room_occupancy[room_name] = RoomOccupancy(**occupancy_data)

        # Reconstruct workflow progress
        workflow_data = data.get("workflow_progress", {})
        workflow_progress = WorkflowProgress(**workflow_data)

        return WorldState(
            robot_states=robot_states,
            hcw_states=hcw_states,
            resource_availability=data.get("resource_availability", {}).copy(),
            room_occupancy=room_occupancy,
            workflow_progress=workflow_progress
        )
