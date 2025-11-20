"""
WorldSimulator - Environment Transition Module
ONLY module allowed to modify WorldState.
Applies validated executor actions and generates new WorldState.
"""

from typing import Dict, List, Optional, Tuple
from copy import deepcopy
from datetime import datetime

from world_spec import WorldSpec
from world_state import WorldState, RobotState, HCWState, RoomOccupancy
from trace_logger import logger, trace_function


class WorldSimulator:
    """
    The ONLY module allowed to modify WorldState.
    Applies validated executor actions and generates new WorldState.

    All state transitions are logged for debugging purposes.
    """

    def __init__(self):
        """Initialize the world simulator."""
        logger.info("WorldSimulator initialized")

    @trace_function
    def step(self,
             validated_actions: Dict[str, Dict],
             world_spec: WorldSpec,
             world_state: WorldState) -> Dict:
        """
        Apply validated executor actions and generate new world state.

        Args:
            validated_actions: Dictionary of validated actions from ExecutionSupervisors
                              Format: {executor_id: {"action": action_name, "params": {...}}}
            world_spec: Static world specification with constraints
            world_state: Current world state (will not be modified)

        Returns:
            Dict containing:
                - "new_world_state": Updated WorldState
                - "notes": Natural language summary of changes
        """
        logger.info("WorldSimulator step started", data={
            "num_actions": len(validated_actions),
            "executor_ids": list(validated_actions.keys())
        })

        # Create a deep copy of the world state to avoid modifying the original
        new_state = world_state.copy()

        # Track changes for summary
        changes = []
        action_results = []

        # Process each validated action
        for executor_id, action_dict in validated_actions.items():
            try:
                result = self._apply_action(
                    executor_id=executor_id,
                    action_dict=action_dict,
                    world_spec=world_spec,
                    world_state=new_state
                )

                action_results.append({
                    "executor_id": executor_id,
                    "action": action_dict.get("action"),
                    "result": result
                })

                if result:
                    changes.append(result)

                logger.action_applied(executor_id, action_dict, result or "No changes")

            except Exception as e:
                error_msg = f"Error applying action for {executor_id}: {str(e)}"
                logger.error(error_msg, error=e, data={
                    "executor_id": executor_id,
                    "action": action_dict
                })
                changes.append(f"ERROR - {executor_id}: {str(e)}")

        # Generate natural language summary
        summary = self._generate_summary(changes, action_results)

        logger.info("WorldSimulator step completed", data={
            "num_changes": len(changes),
            "summary": summary
        })

        return {
            "new_world_state": new_state,
            "notes": summary
        }

    @trace_function
    def _apply_action(self,
                     executor_id: str,
                     action_dict: Dict,
                     world_spec: WorldSpec,
                     world_state: WorldState) -> Optional[str]:
        """
        Apply a single validated action to the world state.

        Args:
            executor_id: ID of the executor performing the action
            action_dict: Action dictionary with "action" and "params"
            world_spec: World specification
            world_state: World state to modify

        Returns:
            str: Description of the change, or None if no change
        """
        action_name = action_dict.get("action")
        params = action_dict.get("params", {})

        logger.debug(f"Applying action {action_name} for {executor_id}", data={
            "action": action_name,
            "params": params
        })

        # Route to specific action handler
        if action_name == "move":
            return self._handle_move(executor_id, params, world_spec, world_state)
        elif action_name == "wait":
            return self._handle_wait(executor_id, params, world_state)
        elif action_name == "escort":
            return self._handle_escort(executor_id, params, world_spec, world_state)
        elif action_name == "ask_question":
            return self._handle_ask_question(executor_id, params, world_state)
        elif action_name == "collect_data":
            return self._handle_collect_data(executor_id, params, world_state)
        elif action_name == "show_content":
            return self._handle_show_content(executor_id, params, world_state)
        elif action_name == "display_map":
            return self._handle_display_map(executor_id, params, world_state)
        else:
            logger.warning(f"Unknown action type: {action_name}")
            return None

    def _handle_move(self,
                    executor_id: str,
                    params: Dict,
                    world_spec: WorldSpec,
                    world_state: WorldState) -> Optional[str]:
        """Handle move action."""
        target_room = params.get("target_room")

        if not target_room:
            logger.error("Move action missing target_room parameter")
            return None

        # Validate room exists
        if not world_spec.is_room_valid(target_room):
            logger.warning(f"Invalid target room: {target_room}")
            return None

        # Check if executor can move
        if not world_spec.can_executor_move(executor_id):
            logger.warning(f"Executor {executor_id} is immobile")
            return None

        # Check if zone is restricted
        if world_spec.is_zone_restricted(target_room):
            logger.warning(f"Target room {target_room} is restricted")
            return None

        # Check room capacity
        max_capacity = world_spec.get_max_room_capacity(target_room)
        if not world_state.is_room_available(target_room, executor_id, max_capacity):
            logger.warning(f"Room {target_room} is at capacity")
            return None

        # Get current location
        if executor_id not in world_state.robot_states:
            logger.error(f"Executor {executor_id} not found in robot_states")
            return None

        old_location = world_state.robot_states[executor_id].location

        # Update robot location
        world_state.robot_states[executor_id].location = target_room

        # Update room occupancy
        self._update_room_occupancy(world_state, executor_id, old_location, target_room)

        logger.state_change(
            "robot_location",
            {"executor_id": executor_id, "location": old_location},
            {"executor_id": executor_id, "location": target_room},
            reason=f"move action to {target_room}"
        )

        return f"{executor_id} moved from {old_location} to {target_room}"

    def _handle_wait(self,
                    executor_id: str,
                    params: Dict,
                    world_state: WorldState) -> Optional[str]:
        """Handle wait action."""
        duration = params.get("duration", 1)

        if executor_id not in world_state.robot_states:
            logger.error(f"Executor {executor_id} not found in robot_states")
            return None

        # Set status to idle during wait
        old_status = world_state.robot_states[executor_id].status
        world_state.robot_states[executor_id].status = "idle"

        logger.state_change(
            "robot_status",
            {"executor_id": executor_id, "status": old_status},
            {"executor_id": executor_id, "status": "idle"},
            reason=f"wait action for {duration} time units"
        )

        return f"{executor_id} waiting for {duration} time units"

    def _handle_escort(self,
                      executor_id: str,
                      params: Dict,
                      world_spec: WorldSpec,
                      world_state: WorldState) -> Optional[str]:
        """Handle escort action."""
        hcw_id = params.get("hcw_id")
        target_room = params.get("target_room")

        if not hcw_id or not target_room:
            logger.error("Escort action missing required parameters")
            return None

        # Validate can interact with HCW
        if not world_state.can_interact_with_hcw(hcw_id, executor_id):
            logger.warning(f"Cannot interact with HCW {hcw_id}")
            return None

        # Validate target room
        if not world_spec.is_room_valid(target_room):
            logger.warning(f"Invalid target room: {target_room}")
            return None

        # Move both robot and HCW
        old_robot_location = world_state.robot_states[executor_id].location
        old_hcw_location = world_state.hcw_states[hcw_id].location

        world_state.robot_states[executor_id].location = target_room
        world_state.robot_states[executor_id].status = "active"

        world_state.hcw_states[hcw_id].location = target_room
        world_state.hcw_states[hcw_id].engagement_state = "in_session"

        # Update room occupancy for both
        self._update_room_occupancy(world_state, executor_id, old_robot_location, target_room)
        self._update_room_occupancy(world_state, hcw_id, old_hcw_location, target_room)

        logger.state_change(
            "escort",
            {"robot": old_robot_location, "hcw": old_hcw_location},
            {"robot": target_room, "hcw": target_room},
            reason=f"escort {hcw_id} to {target_room}"
        )

        return f"{executor_id} escorted {hcw_id} from {old_hcw_location} to {target_room}"

    def _handle_ask_question(self,
                           executor_id: str,
                           params: Dict,
                           world_state: WorldState) -> Optional[str]:
        """Handle ask_question action."""
        hcw_id = params.get("hcw_id")
        question = params.get("question", "general inquiry")

        if not hcw_id:
            logger.error("ask_question action missing hcw_id parameter")
            return None

        # Validate can interact with HCW
        if not world_state.can_interact_with_hcw(hcw_id, executor_id):
            logger.warning(f"Cannot interact with HCW {hcw_id}")
            return None

        # Update robot status
        world_state.robot_states[executor_id].status = "engaged"

        # Update HCW engagement state
        old_engagement = world_state.hcw_states[hcw_id].engagement_state
        world_state.hcw_states[hcw_id].engagement_state = "in_session"

        logger.state_change(
            "hcw_engagement",
            {"hcw_id": hcw_id, "state": old_engagement},
            {"hcw_id": hcw_id, "state": "in_session"},
            reason=f"ask_question by {executor_id}"
        )

        return f"{executor_id} asked {hcw_id}: {question}"

    def _handle_collect_data(self,
                           executor_id: str,
                           params: Dict,
                           world_state: WorldState) -> Optional[str]:
        """Handle collect_data action."""
        data_type = params.get("data_type", "general")
        hcw_id = params.get("hcw_id")

        if not hcw_id:
            logger.error("collect_data action missing hcw_id parameter")
            return None

        # Validate can interact with HCW
        if not world_state.can_interact_with_hcw(hcw_id, executor_id):
            logger.warning(f"Cannot interact with HCW {hcw_id}")
            return None

        # Update robot status
        world_state.robot_states[executor_id].status = "active"

        # Potentially update workflow progress if collecting onboarding data
        if data_type == "onboarding_progress":
            old_progress = world_state.hcw_states[hcw_id].onboarding_progress
            # Increment progress slightly
            new_progress = min(1.0, old_progress + 0.1)
            world_state.hcw_states[hcw_id].onboarding_progress = new_progress

            logger.state_change(
                "onboarding_progress",
                {"hcw_id": hcw_id, "progress": old_progress},
                {"hcw_id": hcw_id, "progress": new_progress},
                reason=f"collect_data by {executor_id}"
            )

        return f"{executor_id} collected {data_type} data from {hcw_id}"

    def _handle_show_content(self,
                           executor_id: str,
                           params: Dict,
                           world_state: WorldState) -> Optional[str]:
        """Handle show_content action."""
        content_type = params.get("content_type", "general")

        if executor_id not in world_state.robot_states:
            logger.error(f"Executor {executor_id} not found in robot_states")
            return None

        # Update robot status
        world_state.robot_states[executor_id].status = "active"

        # If showing safety briefing, update workflow progress
        if content_type == "safety_briefing":
            if not world_state.workflow_progress.safety_briefing_done:
                world_state.workflow_progress.safety_briefing_done = True
                world_state.workflow_progress.overall_progress = max(
                    world_state.workflow_progress.overall_progress, 0.2
                )
                world_state.workflow_progress.current_phase = "safety_briefing_completed"

                logger.state_change(
                    "workflow_progress",
                    {"phase": "initialization"},
                    {"phase": "safety_briefing_completed"},
                    reason=f"show_content safety_briefing by {executor_id}"
                )

        return f"{executor_id} displayed {content_type} content"

    def _handle_display_map(self,
                          executor_id: str,
                          params: Dict,
                          world_state: WorldState) -> Optional[str]:
        """Handle display_map action."""
        map_type = params.get("map_type", "facility_layout")

        if executor_id not in world_state.robot_states:
            logger.error(f"Executor {executor_id} not found in robot_states")
            return None

        # Update robot status
        world_state.robot_states[executor_id].status = "active"

        # If showing ED map, update orientation progress
        if map_type == "ed_layout":
            if not world_state.workflow_progress.orientation_done:
                world_state.workflow_progress.orientation_done = True
                world_state.workflow_progress.overall_progress = max(
                    world_state.workflow_progress.overall_progress, 0.4
                )
                world_state.workflow_progress.current_phase = "orientation_completed"

                logger.state_change(
                    "workflow_progress",
                    {"phase": world_state.workflow_progress.current_phase},
                    {"phase": "orientation_completed"},
                    reason=f"display_map ed_layout by {executor_id}"
                )

        return f"{executor_id} displayed {map_type} map"

    def _update_room_occupancy(self,
                              world_state: WorldState,
                              agent_id: str,
                              old_room: str,
                              new_room: str):
        """Update room occupancy when an agent moves."""
        # Remove from old room
        if old_room and old_room in world_state.room_occupancy:
            occupancy = world_state.room_occupancy[old_room]
            if agent_id in occupancy.current_occupants:
                occupancy.current_occupants.remove(agent_id)
                occupancy.capacity_used = len(occupancy.current_occupants)

                logger.debug(f"Removed {agent_id} from {old_room}")

        # Add to new room
        if new_room:
            if new_room not in world_state.room_occupancy:
                world_state.room_occupancy[new_room] = RoomOccupancy()

            occupancy = world_state.room_occupancy[new_room]
            if agent_id not in occupancy.current_occupants:
                occupancy.current_occupants.append(agent_id)
                occupancy.capacity_used = len(occupancy.current_occupants)

                logger.debug(f"Added {agent_id} to {new_room}")

    def _generate_summary(self, changes: List[str], action_results: List[Dict]) -> str:
        """
        Generate a natural language summary of all changes.

        Args:
            changes: List of change descriptions
            action_results: List of action result dictionaries

        Returns:
            str: Natural language summary
        """
        if not changes:
            return "No changes occurred during this step."

        summary_parts = [
            f"Applied {len(action_results)} action(s) in this step:",
            ""
        ]

        # Group changes by type
        movements = [c for c in changes if "moved" in c or "escorted" in c]
        interactions = [c for c in changes if "asked" in c or "collected" in c or "displayed" in c]
        waits = [c for c in changes if "waiting" in c]
        errors = [c for c in changes if "ERROR" in c]

        if movements:
            summary_parts.append("Movement:")
            for movement in movements:
                summary_parts.append(f"  - {movement}")

        if interactions:
            summary_parts.append("Interactions:")
            for interaction in interactions:
                summary_parts.append(f"  - {interaction}")

        if waits:
            summary_parts.append("Waiting:")
            for wait in waits:
                summary_parts.append(f"  - {wait}")

        if errors:
            summary_parts.append("Errors:")
            for error in errors:
                summary_parts.append(f"  - {error}")

        summary = "\n".join(summary_parts)

        logger.create_summary({
            "total_actions": len(action_results),
            "movements": len(movements),
            "interactions": len(interactions),
            "waits": len(waits),
            "errors": len(errors),
            "full_summary": summary
        })

        return summary
