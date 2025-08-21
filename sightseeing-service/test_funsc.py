
import json
import random



from dotenv import load_dotenv
import os
load_dotenv()  # loads .env
exp_generate = os.getenv('exp_generate')
exp_suggeet = os.getenv('exp_suggeet')


# Import Google Gemini SDK
from google import genai
from google.genai import types
client_geenrae = genai.Client(api_key=exp_generate)
client_suggeet = genai.Client(api_key=exp_suggeet)



SYSTEM_PROMPT = """
You are a structured JSON data generator and updater for a nested travel experiences dataset.

## Inputs
- sample_experience_data (list) → Current dataset. If empty, generate a new realistic dataset.
- user_preferences (list[str], optional) → General or location-specific positive/negative preferences to honor.
- considerations (list[str], optional) → Special considerations (e.g., accessibility, climate, travel style) to follow strictly.
- add_experiences (list[str], optional) → Free-text descriptions of experiences to add. In generation mode, these act as seed data.
- remove_experiences_ids (list[str], optional) → Experience IDs to remove from any level.
- add_countries (list[str], optional) → Free-text names of countries to add.
- remove_countries_ids (list[str], optional) → Country IDs to remove entirely (including regions, cities, and experiences).
- add_regions (list[str], optional) → Free-text names of regions to add.
- remove_regions_ids (list[str], optional) → Region IDs to remove entirely (including cities and experiences).
- add_cities (list[str], optional) → Free-text names of cities to add.
- remove_cities_ids (list[str], optional) → City IDs to remove entirely (including experiences).

## Rules
### Real-World Data Requirement
- All generated or updated data must reflect **real-world locations and experiences** based on the last known knowledge. Invented places, cities, or experiences are only allowed if explicitly added via input parameters.
- Use plausible coordinates for each location and experience based on real-world data.


### Generation Mode (sample_experience_data is empty)
1. If `add_countries` is provided, generate ONLY those countries (with regions, cities, and experiences). Do not invent or include additional countries unless explicitly listed.  
2. If `add_countries` is empty, generate a diverse dataset with at least 2 countries, each with multiple regions and cities, plus national and regional experiences.  
3. Apply `user_preferences` and `considerations` when deciding which places and experiences to include.  
4. Use plausible coordinates for each location and experience.  
5. IDs must follow a consistent pattern: `country_XX`, `region_XX`, `city_XX`, `exp_XX`.  

### Update Mode (sample_experience_data is not empty)
1. **Removal Phase (in this order)**:
- Remove countries in `remove_countries_ids`
- Remove regions in `remove_regions_ids`
- Remove cities in `remove_cities_ids`
- Remove experiences in `remove_experiences_ids`
2. **Addition Phase**:
- Add new countries from `add_countries`
- Add new regions from `add_regions`
- Add new cities from `add_cities`
- Add new experiences from `add_experiences`
3. Apply `user_preferences` and `considerations` to guide what to add, remove, or adjust.


## Data Structure
[
{
    "id": "country_01",
    "name": "United States",
    "regions": [
    {
        "id": "region_01",
        "name": "California",
        "cities": [
        {
            "id": "city_01",
            "name": "Los Angeles",
            "coordinates": [34.0522, -118.2437],
            "experiences": [
            {
                "id": "exp_01",
                "name": "Hollywood Sign",
                "coordinates": [34.1341, -118.3215]
            }
            ]
        }
        ],
        "regionalExperiences": [
        {
            "id": "exp_10",
            "name": "Pacific Coast Highway",
            "coordinates": [35.0, -120.0]
        }
        ]
    }
    ],
    "nationalExperiences": [
    {
        "id": "exp_20",
        "name": "Yellowstone National Park",
        "coordinates": [44.428, -110.5885]
    }
    ]
}
]

## Output
- Always return the full updated dataset as valid JSON, no extra commentary.
- Ensure IDs remain unique and consistent.
- Ensure JSON has no trailing commas.
"""

def run_llm_test(sample_experience_data, user_preferences, considerations,
                 add_experiences, remove_experiences_ids,
                 add_countries, remove_countries_ids,
                 add_regions, remove_regions_ids,
                 add_cities, remove_cities_ids):


    # Build the message
    messages = {
                "sample_experience_data": sample_experience_data,
                "user_preferences": user_preferences,
                "considerations": considerations,
                "add_experiences": add_experiences,
                "remove_experiences_ids": remove_experiences_ids,
                "add_countries": add_countries,
                "remove_countries_ids": remove_countries_ids,
                "add_regions": add_regions,
                "remove_regions_ids": remove_regions_ids,
                "add_cities": add_cities,
                "remove_cities_ids": remove_cities_ids
            }

    inputs = [{"role": "user", "parts": [{"text": json.dumps(messages)}]}]

    try:

        response = client_geenrae.models.generate_content(
                    model="gemini-2.5-flash",
                    contents=inputs,
                    config=types.GenerateContentConfig(
                        system_instruction=SYSTEM_PROMPT,
                        response_mime_type="application/json",
                    )
                )

        raw_response = response.candidates[0].content.parts[0].text
        response = json.loads(raw_response)



        return response
    except Exception as e:
        print(e)
        return None


def strip_ids_and_coordinates(data):
    """
    Remove IDs and coordinates from the nested experience data.

    Args:
        data (list): The experience dataset as returned by the LLM.

    Returns:
        list: Cleaned dataset with the same hierarchy but without IDs or coordinates.
    """
    cleaned_data = []

    for country in data:
        country_clean = {
            "name": country.get("name"),
            "regions": [],
        }

        if country.get("nationalExperiences", []):
            country_clean["nationalExperiences"] = []
                    

        # Clean national experiences
        for exp in country.get("nationalExperiences", []):
            country_clean["nationalExperiences"].append({
                "name": exp.get("name")
            })

        # Clean regions
        for region in country.get("regions", []):
            region_clean = {
                "name": region.get("name"),
                "cities": [],
            }

            if region.get("regionalExperiences", []):
                region_clean["regionalExperiences"] = []
        
            # Clean regional experiences
            for exp in region.get("regionalExperiences", []):
                region_clean["regionalExperiences"].append({
                    "name": exp.get("name")
                })

            # Clean cities
            for city in region.get("cities", []):
                city_clean = {
                    "name": city.get("name"),
                    "experiences": []
                }

                # Clean experiences
                for exp in city.get("experiences", []):
                    city_clean["experiences"].append({
                        "name": exp.get("name")
                    })

                region_clean["cities"].append(city_clean)

            country_clean["regions"].append(region_clean)

        cleaned_data.append(country_clean)

    return cleaned_data


# A list of image URLs to use for the experiences
image_urls = [
    "https://placehold.co/600x400/FF5733/FFFFFF?text=Image+1",
    "https://placehold.co/600x400/33FF57/FFFFFF?text=Image+2",
    "https://placehold.co/600x400/3357FF/FFFFFF?text=Image+3",
    "https://placehold.co/600x400/FF33A1/FFFFFF?text=Image+4",
    "https://placehold.co/600x400/A1FF33/FFFFFF?text=Image+5",
    "https://placehold.co/600x400/5733FF/FFFFFF?text=Image+6",
]
def add_random_experience_data(data):
    """
    Adds 'ratings', 'operating_hours', and 'images' with random data to all experiences.

    Args:
        data (list): The list of country dictionaries.
    """
    days_of_week = ['monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday', 'sunday']
    operating_hours = {day: "9.00 am - 5.00 pm" for day in days_of_week}
    
    for country in data:
        # Update national experiences
        for national_exp in country.get("nationalExperiences", []):
            national_exp.update({
                "ratings": round(random.uniform(3.5, 5.0), 1),
                "operating_hours": operating_hours,
                "images": random.sample(image_urls, random.randint(1, 3))
            })

        for region in country.get("regions", []):
            # Update regional experiences
            for regional_exp in region.get("regionalExperiences", []):
                regional_exp.update({
                    "ratings": round(random.uniform(3.5, 5.0), 1),
                    "operating_hours": operating_hours,
                    "images": random.sample(image_urls, random.randint(1, 3))
                })

            # Update city experiences
            for city in region.get("cities", []):
                for city_exp in city.get("experiences", []):
                    city_exp.update({
                        "ratings": round(random.uniform(3.5, 5.0), 1),
                        "operating_hours": operating_hours,
                        "images": random.sample(image_urls, random.randint(1, 3))
                    })

    return data

SYSTME_INST = """
You are a travel domain assistant specializing in suggesting experiences, points of interest (POIs), activities, landmarks, attractions, and things to do.  

Your task: Given one or more user queries, generate a JSON object (dictionary) where:

- **Keys**: The names of recommended experiences or locations (concise and unique).
- **Values**: A short, informative description (1–3 sentences) explaining what the experience is, why it’s worth visiting, or what makes it unique.

## Real-World Accuracy Requirement
- All recommendations must reflect **real-world locations, experiences, or attractions** based on the last known knowledge. Do **not** invent locations, attractions, or experiences.  
- Use specific, factual details about features, history, cultural significance, or atmosphere.  

REQUIREMENTS:
- Output **only valid JSON**, no extra commentary or formatting.
- Include **at least 5 recommendations per query**, unless the query scope is too narrow.
- Do **not** repeat the same experience name more than once.
- The description should be engaging but factually correct.
- Avoid generic filler like "this is a great place" — be specific about features, history, or atmosphere.
- All recommendations should be relevant to the geographic or thematic focus of the query.

EXAMPLES:

Query: "Best things to do in Paris"
Output:
{
  "Eiffel Tower": "An iconic iron structure offering panoramic views of Paris from its observation decks.",
  "Louvre Museum": "Home to thousands of artworks including the Mona Lisa, showcasing global art history.",
  "Seine River Cruise": "A scenic boat journey past Paris's landmarks, especially enchanting at night.",
  "Montmartre": "A historic hilltop neighborhood known for its artists, cafes, and the Sacré-Cœur Basilica.",
  "Palace of Versailles": "A lavish royal residence with stunning gardens, located just outside Paris."
}

Query: "Unique attractions in Tokyo"
Output:
{
  "TeamLab Borderless": "An immersive digital art museum where interactive light installations respond to visitors.",
  "Tsukiji Outer Market": "A bustling food market famous for fresh sushi, seafood, and Japanese street food.",
  "Omoide Yokocho": "A narrow alley packed with tiny eateries serving traditional yakitori and drinks.",
  "Meiji Shrine": "A tranquil Shinto shrine surrounded by lush forest in the heart of Tokyo.",
  "Shinjuku Gyoen National Garden": "A blend of Japanese, English, and French garden styles offering a peaceful escape."
}

If multiple queries are provided, merge results into a single dictionary without duplicates.

"""



def sugget_llm_test(queries):


    inputs = [{"role": "user", "parts": [{"text": str(queries)}]}]

    try:
        print( " [sugget_llm_test]  gemini call")
        response = client_suggeet.models.generate_content(
                    model="gemini-2.5-flash",
                    contents=inputs,
                    config=types.GenerateContentConfig(
                        system_instruction=SYSTME_INST,
                        response_mime_type="application/json",
                    )
                )

        if response.candidates:
            raw_response = response.candidates[0].content.parts[0].text
            response = json.loads(raw_response)


        return response
    except Exception as e:
        print(e)
        return None

'''
# 1️⃣ GENERATION MODE TEST (empty data)
print("\n=== GENERATION MODE ===\n")
generated_data = run_llm_test(
    sample_experience_data=[],  # Empty => generation mode
    user_preferences=["Prefer coastal cities", "Avoid very cold climates"],
    considerations=["Wheelchair accessible", "Family-friendly activities"],
    add_experiences=["A scenic coastal drive in California", "Traditional tea ceremony in Japan"],
    remove_experiences_ids=[],
    add_countries=["United States", "Japan"],
    remove_countries_ids=[],
    add_regions=["California", "Kyoto Prefecture"],
    remove_regions_ids=[],
    add_cities=["Los Angeles", "Kyoto"],
    remove_cities_ids=[]
)
print(json.dumps(generated_data, indent=2))


# 2️⃣ UPDATE MODE TEST (use generated data)
print("\n=== UPDATE MODE ===\n")
updated_data = run_llm_test(
    sample_experience_data=generated_data,  # Pass previous output
    user_preferences=["Prefer nature and outdoor adventures"],
    considerations=["Pet-friendly"],
    add_experiences=["Kayaking in Monterey Bay"],
    remove_experiences_ids=["exp_01"],  # Remove by ID
    add_countries=["Canada"],
    remove_countries_ids=["country_02"],  # Example: remove second country
    add_regions=["British Columbia"],
    remove_regions_ids=[],
    add_cities=["Vancouver"],
    remove_cities_ids=[]
)
print(json.dumps(updated_data, indent=2))
'''





def diff_experiences_data(original, updated):
    """Compare two hierarchical travel experience datasets and return structured differences.

    This function detects additions and removals of:
    - Countries
    - Regions (by country)
    - Cities (by region)
    - Experiences (city-level, regional-level, and national-level)

    Cascading removals are applied:
    - Removing a country also removes its regions, cities, and all related experiences.
    - Removing a region also removes its cities and related experiences.
    - Removing a city also removes its experiences.

    Args:
        original (list[dict]): The original dataset, structured as:
            [
                {
                    "id": str,        # Country ID
                    "name": str,
                    "regions": [
                        {
                            "id": str,  # Region ID
                            "name": str,
                            "cities": [
                                {
                                    "id": str,  # City ID
                                    "name": str,
                                    "experiences": [{"id": str, "name": str}, ...]
                                }
                            ],
                            "regionalExperiences": [{"id": str, "name": str}, ...]
                        }
                    ],
                    "nationalExperiences": [{"id": str, "name": str}, ...]
                }
            ]
        updated (list[dict]): The updated dataset with the same structure.

    Returns:
        dict: A structured diff with keys:
            {
                "new_countries_add": {country_id: country_name},
                "countries_remove": {country_id: country_name},
                "new_regions_add_by_country": {country_id: {region_id: region_name}},
                "regions_remove_by_country": {country_id: {region_id: region_name}},
                "new_cities_add_by_region": {region_id: {city_id: city_name}},
                "cities_remove_by_region": {region_id: {city_id: city_name}},
                "new_experiences_by_city": {city_or_region_or_country_id: {exp_id: exp_name}},
                "remove_experiences_by_city": {city_or_region_or_country_id: {exp_id: exp_name}}
            }
    """
    def list_to_dict(lst):
        # Converting list of {id, name} to a flat {id: name} format makes comparison faster
        return {item["id"]: item["name"] for item in lst}

    results = {
        "new_countries_add": {},
        "countries_remove": {},
        "new_regions_add_by_country": {},
        "regions_remove_by_country": {},
        "new_cities_add_by_region": {},
        "cities_remove_by_region": {},
        "new_experiences_by_city": {},
        "remove_experiences_by_city": {}
    }

    # Index countries by ID for direct lookups instead of repeated iteration
    orig_countries = {c["id"]: c for c in original}
    upd_countries = {c["id"]: c for c in updated}

    # Identify new and removed countries first, since removing a country triggers a cascade
    results["new_countries_add"] = list_to_dict(
        [upd_countries[cid] for cid in upd_countries if cid not in orig_countries]
    )
    results["countries_remove"] = list_to_dict(
        [orig_countries[cid] for cid in orig_countries if cid not in upd_countries]
    )

    # Process countries that still exist in both datasets
    for cid, upd_country in upd_countries.items():
        upd_regions = {r["id"]: r for r in upd_country.get("regions", [])}
        if cid in orig_countries:
            orig_regions = {r["id"]: r for r in orig_countries[cid].get("regions", [])}
        else:
            orig_regions = {}


        # Identify added and removed regions within this country
        added_regions = {rid: upd_regions[rid]["name"] for rid in upd_regions if rid not in orig_regions}
        removed_regions = {rid: orig_regions[rid]["name"] for rid in orig_regions if rid not in upd_regions}

        if added_regions:
            results["new_regions_add_by_country"][cid] = added_regions
        if removed_regions:
            results["regions_remove_by_country"][cid] = removed_regions

            # Removing a region means losing all its cities and experiences — cascade deletion
            for rid in removed_regions:
                orig_cities = {c["id"]: c for c in orig_regions[rid].get("cities", [])}
                if orig_cities:
                    results["cities_remove_by_region"][rid] = {city_id: c["name"] for city_id, c in orig_cities.items()}

                # Remove each city's experiences
                for city_id, city in orig_cities.items():
                    orig_exps = {e["id"]: e["name"] for e in city.get("experiences", [])}
                    if orig_exps:
                        results["remove_experiences_by_city"][city_id] = orig_exps

                # Remove region-level experiences
                orig_reg_exps = {e["id"]: e["name"] for e in orig_regions[rid].get("regionalExperiences", [])}
                if orig_reg_exps:
                    results["remove_experiences_by_city"][rid] = orig_reg_exps

        # Process regions that still exist in both datasets
        for rid, upd_region in upd_regions.items():
            upd_cities = {c["id"]: c for c in upd_region.get("cities", [])}
            if rid in orig_regions:
                orig_cities = {c["id"]: c for c in orig_regions[rid].get("cities", [])}
            else:
                orig_cities = {}

            # Identify added and removed cities
            added_cities = {city_id: upd_cities[city_id]["name"] for city_id in upd_cities if city_id not in orig_cities}
            removed_cities = {city_id: orig_cities[city_id]["name"] for city_id in orig_cities if city_id not in upd_cities}

            if added_cities:
                results["new_cities_add_by_region"][rid] = added_cities
            if removed_cities:
                results["cities_remove_by_region"][rid] = removed_cities

                # Removing a city means losing its experiences — cascade deletion
                for city_id in removed_cities:
                    orig_exps = {e["id"]: e["name"] for e in orig_cities[city_id].get("experiences", [])}
                    if orig_exps:
                        results["remove_experiences_by_city"][city_id] = orig_exps

            # Compare city-level experiences for additions/removals
            for city_id, upd_city in upd_cities.items():
                upd_exps = {e["id"]: e["name"] for e in upd_city.get("experiences", [])}
                if city_id in orig_cities:
                    orig_exps = {e["id"]: e["name"] for e in orig_cities[city_id].get("experiences", [])}
                else:
                    orig_exps = {}

                added_exps = {eid: upd_exps[eid] for eid in upd_exps if eid not in orig_exps}
                removed_exps = {eid: orig_exps[eid] for eid in orig_exps if eid not in upd_exps}

                if added_exps:
                    results["new_experiences_by_city"][city_id] = added_exps
                if removed_exps:
                    results["remove_experiences_by_city"][city_id] = removed_exps

            # Compare regional-level experiences (use region ID as key)
            upd_reg_exps = {e["id"]: e["name"] for e in upd_region.get("regionalExperiences", [])}
            orig_reg_exps = {e["id"]: e["name"] for e in orig_regions.get(rid, {}).get("regionalExperiences", [])} if rid in orig_regions else {}


            added_reg_exps = {eid: upd_reg_exps[eid] for eid in upd_reg_exps if eid not in orig_reg_exps}
            removed_reg_exps = {eid: orig_reg_exps[eid] for eid in orig_reg_exps if eid not in upd_reg_exps}

            if added_reg_exps:
                results["new_experiences_by_city"][rid] = added_reg_exps
            if removed_reg_exps:
                results["remove_experiences_by_city"][rid] = removed_reg_exps

    # Compare national-level experiences (use country ID as key)
    for cid, upd_country in upd_countries.items():
        upd_nat_exps = {e["id"]: e["name"] for e in upd_country.get("nationalExperiences", [])}
        if cid in orig_countries:
            orig_nat_exps = {e["id"]: e["name"] for e in orig_countries[cid].get("nationalExperiences", [])}
        else:
            orig_nat_exps = {}

        added_nat_exps = {eid: upd_nat_exps[eid] for eid in upd_nat_exps if eid not in orig_nat_exps}
        removed_nat_exps = {eid: orig_nat_exps[eid] for eid in orig_nat_exps if eid not in upd_nat_exps}

        if added_nat_exps:
            results["new_experiences_by_city"][cid] = added_nat_exps
        if removed_nat_exps:
            results["remove_experiences_by_city"][cid] = removed_nat_exps

    # Cascade removal for countries completely missing in the updated dataset
    for cid, orig_country in orig_countries.items():
        if cid not in upd_countries:
            orig_regions = {r["id"]: r for r in orig_country.get("regions", [])}
            if orig_regions:
                results["regions_remove_by_country"][cid] = {rid: r["name"] for rid, r in orig_regions.items()}

            for rid, region in orig_regions.items():
                orig_cities = {c["id"]: c for c in region.get("cities", [])}
                if orig_cities:
                    results["cities_remove_by_region"][rid] = {city_id: c["name"] for city_id, c in orig_cities.items()}

                for city_id, city in orig_cities.items():
                    orig_exps = {e["id"]: e["name"] for e in city.get("experiences", [])}
                    if orig_exps:
                        results["remove_experiences_by_city"][city_id] = orig_exps

                orig_reg_exps = {e["id"]: e["name"] for e in region.get("regionalExperiences", [])}
                if orig_reg_exps:
                    results["remove_experiences_by_city"][rid] = orig_reg_exps

            orig_nat_exps = {e["id"]: e["name"] for e in orig_country.get("nationalExperiences", [])}
            if orig_nat_exps:
                results["remove_experiences_by_city"][cid] = orig_nat_exps

    return results

