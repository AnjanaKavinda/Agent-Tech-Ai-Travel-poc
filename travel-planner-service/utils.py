# utils.py
import aiohttp
import asyncio
from typing import Dict, Any

# In-memory user state (for prototype)
user_states: Dict[str, Dict[str, Any]] = {}
user_locks: Dict[str, asyncio.Lock] = {}

# ---------------------------
# User state locks
# ---------------------------
def get_user_lock(user_id: str) -> asyncio.Lock:
    # A lock is needed to prevent race conditions when multiple
    # coroutines try to access or modify a user's state at the same time.
    if user_id not in user_locks:
        print(f"DEBUG: Creating new lock for user_id: {user_id}")
        user_locks[user_id] = asyncio.Lock()
    print(f"DEBUG: Retrieving lock for user_id: {user_id}")
    return user_locks[user_id]


# ---------------------------
# Save user state safely
# ---------------------------
async def save_user_state(user_id: str, key: str, value: Any):
    print(f"DEBUG: Attempting to save state for user_id: {user_id} with key: {key}")
    lock = get_user_lock(user_id)
    async with lock:    
        print(f"DEBUG: Lock acquired for user_id: {user_id}")
        user_states[user_id] = user_states.get(user_id, {})
        user_states[user_id][key] = value
        #print(f"DEBUG: State saved. Current state for user_id {user_id}: {user_states.get(user_id)}")
    print(f"DEBUG: Lock released for user_id: {user_id}")


async def save_user_state_changes(user_id: str, key: str, value: Any):
    print(f"DEBUG: Attempting to save changes to list for user_id: {user_id} with key: {key}")
    lock = get_user_lock(user_id)
    async with lock:
        print(f"DEBUG: Lock acquired for user_id: {user_id}")
        user_states[user_id] = user_states.get(user_id, {})
        
        # Ensure the key exists and is a list before appending
        if key not in user_states[user_id] or not isinstance(user_states[user_id][key], list):
            print(f"WARNING: Key '{key}' not found or is not a list. Initializing with a new list.")
            user_states[user_id][key] = []

        consolidated_updates_list = user_states[user_id][key]
        consolidated_updates_list.append(value)
        user_states[user_id][key] = consolidated_updates_list
        #print(f"DEBUG: Change appended. Current state for user_id {user_id}: {user_states.get(user_id)}")
    print(f"DEBUG: Lock released for user_id: {user_id}")


# ---------------------------
# Get user state safely
# ---------------------------
def get_user_state(user_id: str) -> Dict[str, Any]:
    print(f"DEBUG: Retrieving state for user_id: {user_id}")
    return user_states.get(user_id, {})
# ---------------------------
# Create a fresh state
# ---------------------------
async def create_fresh_state(user_id: str) -> Dict[str, Any]:
    """Create a new fresh state for the given user."""
    print(f"DEBUG: Creating a fresh state for user_id: {user_id}")
    lock = get_user_lock(user_id)
    async with lock:
        print(f"DEBUG: Lock acquired for user_id: {user_id}")
        # Fresh state template
        fresh_state = {
            "raw_experience_response": {},
            "raw_itinerary_response": {},
            "consolidated_updates_list": []
        }
        user_states[user_id] = fresh_state
        print(f"DEBUG: Fresh state created for user_id: {user_id}. State: {fresh_state}")
        return fresh_state
    

# ---------------------------
# Call microservice async
# ---------------------------
async def call_microservice(url: str, payload: dict) -> dict:
    #print(f"DEBUG: Initiating call to microservice at URL: {url}")
    #print(f"DEBUG: Payload for the call: {payload}")
    
    async with aiohttp.ClientSession() as session:
        try:
            async with session.post(url, json=payload) as resp:
                print(f"DEBUG: Microservice response status code: {resp.status}")
                resp.raise_for_status() # This will raise an exception for 4xx or 5xx status codes
                result = await resp.json()
               # print(f"DEBUG: Microservice call successful. Response: {result}")
                return result
        except aiohttp.ClientError as e:
            print(f"ERROR: Failed to call microservice at {url}. Exception: {e}")
            raise # Re-raise the exception to be handled by the caller


# merge all the consolidated updates
def merge_diff_results(results_list):
    """Merge multiple diff_experiences_data outputs into a single combined result.
    
    Deduplicates entries so the same ID is not repeated across runs.
    
    Args:
        results_list (list[dict]): A list of results dicts from diff_experiences_data().
    
    Returns:
        dict: A merged results dictionary with all keys combined, duplicates removed.
    """
    merged = {
        "new_countries_add": {},
        "countries_remove": {},
        "new_regions_add_by_country": {},
        "regions_remove_by_country": {},
        "new_cities_add_by_region": {},
        "cities_remove_by_region": {},
        "new_experiences_by_city": {},
        "remove_experiences_by_city": {}
    }

    for result in results_list:
        for key, value in result.items():
            if key in ("new_countries_add", "countries_remove"):
                for cid, cname in value.items():
                    merged[key][cid] = cname  # overwrite if duplicate

            else:
                for parent_id, subdict in value.items():
                    if parent_id not in merged[key]:
                        merged[key][parent_id] = {}
                    for child_id, child_name in subdict.items():
                        merged[key][parent_id][child_id] = child_name  # overwrite if duplicate

    return merged





def clean_conflicts_with_truth(merged_diffs, updated_experiences_data):
    """Remove conflicting entries from merged diffs based on absolute truth data.
    
    This ensures that "add" sections only contain IDs present in the truth data,
    and "remove" sections only contain IDs absent from the truth data.
    
    Args:
        merged_diffs (dict): The merged diff results from merge_diff_results().
        updated_experiences_data (dict): The most recent truth dataset.
    
    Returns:
        dict: Cleaned merged diffs with conflicts resolved.
    """

    # --- Countries ---
    # Remove added countries that aren't in truth
    merged_diffs["new_countries_add"] = {
        cid: cname
        for cid, cname in merged_diffs["new_countries_add"].items()
        if cid in updated_experiences_data.get("countries", {})
    }
    # Remove removed countries that are in truth
    merged_diffs["countries_remove"] = {
        cid: cname
        for cid, cname in merged_diffs["countries_remove"].items()
        if cid not in updated_experiences_data.get("countries", {})
    }

    # --- Regions ---
    def filter_nested_add(nested_dict, truth_parent_key, truth_child_key):
        """Keep only children in truth data for nested 'add' fields."""
        cleaned = {}
        for parent_id, children in nested_dict.items():
            if parent_id in updated_experiences_data.get(truth_parent_key, {}):
                truth_children = updated_experiences_data[truth_parent_key][parent_id].get(truth_child_key, {})
                valid_children = {cid: cname for cid, cname in children.items() if cid in truth_children}
                if valid_children:
                    cleaned[parent_id] = valid_children
        return cleaned

    def filter_nested_remove(nested_dict, truth_parent_key, truth_child_key):
        """Keep only children absent in truth data for nested 'remove' fields."""
        cleaned = {}
        for parent_id, children in nested_dict.items():
            truth_children = updated_experiences_data.get(truth_parent_key, {}).get(parent_id, {}).get(truth_child_key, {})
            invalid_children = {cid: cname for cid, cname in children.items() if cid not in truth_children}
            if invalid_children:
                cleaned[parent_id] = invalid_children
        return cleaned

    # Regions add/remove
    merged_diffs["new_regions_add_by_country"] = filter_nested_add(
        merged_diffs["new_regions_add_by_country"], "countries", "regions"
    )
    merged_diffs["regions_remove_by_country"] = filter_nested_remove(
        merged_diffs["regions_remove_by_country"], "countries", "regions"
    )

    # Cities add/remove
    merged_diffs["new_cities_add_by_region"] = filter_nested_add(
        merged_diffs["new_cities_add_by_region"], "regions", "cities"
    )
    merged_diffs["cities_remove_by_region"] = filter_nested_remove(
        merged_diffs["cities_remove_by_region"], "regions", "cities"
    )

    # Experiences add/remove
    merged_diffs["new_experiences_by_city"] = filter_nested_add(
        merged_diffs["new_experiences_by_city"], "cities", "experiences"
    )
    merged_diffs["remove_experiences_by_city"] = filter_nested_remove(
        merged_diffs["remove_experiences_by_city"], "cities", "experiences"
    )

    return merged_diffs
