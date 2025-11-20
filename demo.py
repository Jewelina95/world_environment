#!/usr/bin/env python3
"""
Demo script showing how to use the World Environment system.

This script demonstrates:
1. Creating a world specification with constraints
2. Initializing world state with robots and HCWs
3. Running simulation steps with validated actions
4. Tracking state changes through trace logs
"""

import sys
from pathlib import Path

# Add the current directory to path
sys.path.insert(0, str(Path(__file__).parent))

from environment_config import EnvironmentConfig
from world_simulator import WorldSimulator
from trace_logger import logger


def print_section(title):
    """Print a formatted section header."""
    print("\n" + "="*70)
    print(f"  {title}")
    print("="*70)


def print_state_summary(world_state):
    """Print a summary of the current world state."""
    print("\nCurrent World State:")
    print(f"  Robots:")
    for robot_id, robot in world_state.robot_states.items():
        print(f"    - {robot_id}: {robot.location} ({robot.status})")

    print(f"\n  HCWs:")
    for hcw_id, hcw in world_state.hcw_states.items():
        print(f"    - {hcw_id}: {hcw.location} ({hcw.engagement_state}, "
              f"onboarding: {hcw.onboarding_progress:.0%})")

    print(f"\n  Workflow Progress: {world_state.workflow_progress.overall_progress:.0%} "
          f"(Phase: {world_state.workflow_progress.current_phase})")


def main():
    """Run the demo simulation."""
    print_section("World Environment Demo")

    # Step 1: Create configuration and initialize world
    print_section("Step 1: Initialize World")

    config = EnvironmentConfig()

    # Create world specification
    world_spec = config.create_default_world_spec()
    print(f"\n✓ Created WorldSpec with {len(world_spec.rooms)} rooms")
    print(f"  - ED Rooms: {len([r for r in world_spec.rooms if r.startswith('ED')])}")
    print(f"  - Support Areas: {len([r for r in world_spec.rooms if not r.startswith('ED') and r not in world_spec.hard_constraints['restricted_zones']])}")
    print(f"  - Restricted Zones: {len(world_spec.hard_constraints['restricted_zones'])}")

    # Create initial world state
    robot_configs = [
        {"id": "nav_robot_1", "type": "NavigationRobot", "location": "staff_lounge"},
        {"id": "info_collect_1", "type": "InformationCollectionRobot", "location": "orientation_room"},
        {"id": "info_display_1", "type": "InformationDisplayRobot", "location": "orientation_room"}
    ]

    hcw_configs = [
        {"id": "new_hcw_1", "location": "staff_lounge"}
    ]

    world_state = config.create_initial_world_state(
        robot_configs=robot_configs,
        hcw_configs=hcw_configs
    )

    print(f"\n✓ Created initial WorldState")
    print_state_summary(world_state)

    # Step 2: Create simulator
    print_section("Step 2: Create Simulator")
    simulator = WorldSimulator()
    print("✓ WorldSimulator initialized")

    # Step 3: Run simulation with safety briefing
    print_section("Step 3: Display Safety Briefing")

    actions = {
        "info_display_1": {
            "action": "show_content",
            "params": {"content_type": "safety_briefing"}
        }
    }

    result = simulator.step(actions, world_spec, world_state)
    world_state = result["new_world_state"]

    print("\n" + result["notes"])
    print_state_summary(world_state)

    # Step 4: Escort HCW to orientation room
    print_section("Step 4: Escort HCW to Orientation")

    actions = {
        "nav_robot_1": {
            "action": "escort",
            "params": {
                "hcw_id": "new_hcw_1",
                "target_room": "orientation_room"
            }
        }
    }

    result = simulator.step(actions, world_spec, world_state)
    world_state = result["new_world_state"]

    print("\n" + result["notes"])
    print_state_summary(world_state)

    # Step 5: Display map for orientation
    print_section("Step 5: Display ED Layout Map")

    actions = {
        "info_display_1": {
            "action": "display_map",
            "params": {"map_type": "ed_layout"}
        }
    }

    result = simulator.step(actions, world_spec, world_state)
    world_state = result["new_world_state"]

    print("\n" + result["notes"])
    print_state_summary(world_state)

    # Step 6: Collect onboarding data
    print_section("Step 6: Collect Onboarding Data")

    actions = {
        "info_collect_1": {
            "action": "collect_data",
            "params": {
                "hcw_id": "new_hcw_1",
                "data_type": "onboarding_progress"
            }
        }
    }

    result = simulator.step(actions, world_spec, world_state)
    world_state = result["new_world_state"]

    print("\n" + result["notes"])
    print_state_summary(world_state)

    # Step 7: Move navigation robot to ED area
    print_section("Step 7: Begin ED Tour")

    actions = {
        "nav_robot_1": {
            "action": "move",
            "params": {"target_room": "ED1"}
        }
    }

    result = simulator.step(actions, world_spec, world_state)
    world_state = result["new_world_state"]

    print("\n" + result["notes"])
    print_state_summary(world_state)

    # Step 8: Multiple simultaneous actions
    print_section("Step 8: Multiple Simultaneous Actions")

    actions = {
        "nav_robot_1": {
            "action": "move",
            "params": {"target_room": "ED2"}
        },
        "info_collect_1": {
            "action": "ask_question",
            "params": {
                "hcw_id": "new_hcw_1",
                "question": "How comfortable are you with the orientation so far?"
            }
        }
    }

    result = simulator.step(actions, world_spec, world_state)
    world_state = result["new_world_state"]

    print("\n" + result["notes"])
    print_state_summary(world_state)

    # Final summary
    print_section("Demo Complete!")
    print(f"\n✓ Simulation completed successfully")
    print(f"✓ All state changes logged to: {logger.get_session_file()}")
    print(f"\n📊 Final State Summary:")
    print_state_summary(world_state)

    # Show trace log location
    print(f"\n📝 Trace logs available at:")
    print(f"   {logger.get_session_file()}")
    print(f"\n💡 Tip: Review the trace logs to see detailed logging of all operations,")
    print(f"   including validation checks, state changes, and action applications.")


if __name__ == "__main__":
    main()
