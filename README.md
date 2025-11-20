# World Environment

## Overview
Contains world model components including WorldSpec, WorldState, and WorldSimulator that define and manage the simulation environment.

## Components

### 1. WorldSpec (Static World Specification)
**Purpose**: Defines immutable constraints and properties
**Location**: `world_spec.py`

```python
class WorldSpec:
    """
    Static, immutable properties that never change during simulation.
    
    Required Fields:
    1. allowed_tools_per_executor: Dict[executor_id, List[tools]]
       - NavigationRobot: ["move", "wait", "escort"] 
       - InformationCollectionRobot: ["ask_question", "collect_data"]
       - InformationDisplayRobot: ["show_content", "display_map"]
    
    2. rooms: List[str] 
       - Valid room names: ["staff_lounge", "ED12", "ED3", "orientation_room", ...]
    
    3. hard_constraints: Dict
       - restricted_zones: ["ICU", "surgery_prep"]
       - immobile_executors: ["InformationDisplayRobot"] 
       - max_room_capacity: {"default": 3, "staff_lounge": 5}
       - privacy_restrictions: {...}
    
    Validation Functions:
    - is_tool_allowed(executor_id, tool_name) -> bool
    - is_room_valid(room_name) -> bool  
    - is_zone_restricted(room_name) -> bool
    - can_executor_move(executor_id) -> bool
    """
```

### 2. WorldState (Dynamic World State)
**Purpose**: Tracks evolving environment state
**Location**: `world_state.py`

```python
class WorldState:
    """
    Dynamic state that changes as executors interact with environment.
    Updated ONLY by WorldSimulator.
    
    Required Fields:
    1. robot_states: Dict[executor_id, robot_state]
       - location: str
       - status: "idle" | "active" | "engaged"
       - orientation: optional flags
    
    2. hcw_states: Dict[hcw_id, hcw_state]  
       - location: str
       - engagement_state: "available" | "busy" | "in_session"
       - fatigue_level: 0.0-1.0
       - onboarding_progress: 0.0-1.0
    
    3. resource_availability: Dict[resource_type, count]
       - ppe_items: int
       - tablets: int  
       - badges: int
    
    4. room_occupancy: Dict[room_name, occupancy_info]
       - current_occupants: List[agent_id]
       - capacity_used: int
       - environmental_conditions: {...}
    
    5. workflow_progress: Dict
       - safety_briefing_done: bool
       - orientation_done: bool
       - overall_progress: 0.0-1.0
       - current_phase: str
    
    Validation Functions:
    - is_room_available(room_name, agent_id) -> bool
    - can_interact_with_hcw(hcw_id, executor_id) -> bool
    - get_available_resources(resource_type) -> int
    - get_workflow_status() -> Dict
    """
```

### 3. WorldSimulator (Environment Transition Module)
**Purpose**: Applies validated actions and updates WorldState
**Location**: `world_simulator.py`

```python
class WorldSimulator:
    """
    ONLY module allowed to modify WorldState.
    Applies validated executor actions and generates new WorldState.
    
    Core Function:
    def step(validated_actions: Dict[str, ActionDict], 
             world_spec: WorldSpec, 
             world_state: WorldState) -> Dict:
        
        Input: validated_actions from ExecutionSupervisors
        Output: {
          "new_world_state": WorldState,
          "notes": "Natural language summary of changes"
        }
    
    Key Responsibilities:
    1. Apply validated executor actions to environment
    2. Enforce WorldSpec static constraints 
    3. Update WorldState dynamic fields:
       - Robot/HCW locations and states
       - Room occupancy changes
       - Resource consumption
       - Workflow progress updates
    4. Generate natural language summary of changes
    5. Handle simultaneous actions and conflicts
    
    State Update Rules:
    - Movement: Update robot/HCW locations, room occupancy
    - Interaction: Update engagement states, progress tracking  
    - Resource Use: Decrement available resources
    - Workflow: Advance onboarding milestones
    
    Conflict Resolution:
    - Handle simultaneous room entry attempts
    - Manage resource contention
    - Resolve interaction conflicts
    """
```

### 4. Environment Configuration
**Purpose**: Configuration and initialization
**Location**: `environment_config.py`

```python
class EnvironmentConfig:
    """
    Configuration for initializing WorldSpec and WorldState.
    
    Default Hospital Layout:
    - ED rooms: ED1, ED2, ED3, ..., ED15
    - Support areas: staff_lounge, break_room, supply_room
    - Restricted: ICU, surgery_prep, admin_office
    
    Default Resources:
    - PPE: masks, gloves, gowns
    - Equipment: tablets, badges, clipboards
    - Information: maps, checklists, protocols
    
    Default Workflow:
    1. Safety briefing
    2. ED tour and orientation  
    3. Equipment familiarization
    4. Protocol review
    5. Supervised practice
    
    Initialization Functions:
    - create_default_world_spec() -> WorldSpec
    - create_initial_world_state() -> WorldState
    - load_config_from_file(path) -> Config
    """
```

## Dependencies
- JSON for state serialization
- Dataclasses for structured data
- Type hints for validation

## Testing
Each component should include comprehensive unit tests for state transitions, constraint validation, and configuration loading.