from pydantic import BaseModel
from typing import Optional, List, Dict, Union
import json
# Import Google Gemini SDK
from google.genai import types


def fill_placeholders(templates: List[str], keywords: List[str]) -> List[str]:
    """
    Replace 'activity' in each template in templates with each keyword in keywords, returning all combinations.
    Args:
        templates: List of string templates containing the word 'activity'.
        keywords: List of words to insert into the templates.
    Returns:
        List of strings with activity filled.
    """
    filled_templates = []
    for template in templates:
        for keyword in keywords:
            filled = template.replace("activity", keyword)
            filled_templates.append(filled)
    return filled_templates


def normalize_travel_preferences(preferred: str, avoided: str, client) -> tuple:
    """
    Normalizes positive and negative travel preferences using Gemini 1.5 Flash.
    Args:
        preferred: String of user preferred travel attributes.
        avoided: String of user avoided travel attributes.
        client: Gemini client instance.
    Returns:
        Tuple of (preferred_attributes: List[str], avoided_attributes: List[str])
    """
    class AttributesPreference(BaseModel):
        response_list: List[str]

    # System instruction for preferred attributes
    preferred_instruction = """Convert user's travel preferences into canonical attributes.\n                Rules:\n                1. Map phrases to closest attribute (e.g., 'tall places' → 'elevated viewpoints')\n                2. Ignore emotional words ('love', 'like')\n\n                Examples:\n                - 'love quiet spots' → ['quiet areas']\n                - 'interested in old temples' → ['historical architecture', 'cultural sites']\n\n                The final response is a list of the canonical attributes.\n                """
    preferred_response = None
    try:
        preferred_response = client.models.generate_content(
            model="gemini-1.5-flash",
            contents=preferred,
            config=types.GenerateContentConfig(
                system_instruction=preferred_instruction,
                response_mime_type="application/json",
                response_schema=AttributesPreference
            )
        )
    except Exception as e:
        print(f"Error during Gemini API call for preferred preferences: {e}")

    # System instruction for avoided attributes
    avoided_instruction = """Convert avoidance travel preferences into canonical attributes:\nRules:\n1. Generalize specifics (e.g., 'nightclubs' → 'nightlife')\n2. Use negation form ('noisy' → 'loud environments')\n\nExamples:\n- 'avoid parties' → ['nightlife']\n- 'hate busy places' → ['crowded spaces']\n\nThe final response is a list of the canonical attributes.\n"""
    avoided_response = None
    try:
        avoided_response = client.models.generate_content(
            model="gemini-1.5-flash",
            contents=avoided,
            config=types.GenerateContentConfig(
                system_instruction=avoided_instruction,
                response_mime_type="application/json",
                response_schema=AttributesPreference
            )
        )
    except Exception as e:
        print(f"Error during Gemini API call for avoided preferences: {e}")

    preferred_attributes = []
    avoided_attributes = []
    if preferred_response and preferred_response.text:
        try:
            parsed_preferred = json.loads(preferred_response.text)
            if isinstance(parsed_preferred, dict) and "response_list" in parsed_preferred:
                preferred_attributes = parsed_preferred["response_list"]
            else:
                print(f"Unexpected JSON structure for preferred preferences: {preferred_response.text}")
        except json.JSONDecodeError as e:
            print(f"Error decoding JSON for preferred preferences: {e}")
            print(f"Raw preferred response text: {preferred_response.text}")
    elif preferred_response:
        print("Warning: preferred_response.text is empty for preferred preferences.")

    if avoided_response and avoided_response.text:
        try:
            parsed_avoided = json.loads(avoided_response.text)
            if isinstance(parsed_avoided, dict) and "response_list" in parsed_avoided:
                avoided_attributes = parsed_avoided["response_list"]
            else:
                print(f"Unexpected JSON structure for avoided preferences: {avoided_response.text}")
        except json.JSONDecodeError as e:
            print(f"Error decoding JSON for avoided preferences: {e}")
            print(f"Raw avoided response text: {avoided_response.text}")
    elif avoided_response:
        print("Warning: avoided_response.text is empty for avoided preferences.")

    return preferred_attributes, avoided_attributes


def extract_standardized_locations(sentences: List[str], client) -> List[str]:
    """
    Extracts standardized location strings from sentences using Gemini.
    Args:
        sentences: List of sentences describing travel activities or locations.
        client: Gemini client instance.
    Returns:
        List of standardized location strings.
    """
    class Locations(BaseModel):
        response_list: List[str]

    system_instruction = """
        You are an information extraction assistant. Your task is to analyze sentences that describe travel activities or locations. From each sentence, extract the city, region (if any), and country, and then rephrase the sentence in the following standardized format:\n\n        activity in <city> in <country>\n\n        - Replace the specific action or attraction in the original sentence with the word 'activity'.\n        - If a region or province is mentioned between the city and the country, treat it as the city only if it is the primary location mentioned.\n        - Prioritize the city that directly precedes the country in the sentence.\n        - Keep the country name exactly as stated.\n        - Return a list of simplified strings, one for each input sentence, using the format above.\n\n        Example Input:\n        - 'Visit the Lotus Tower in colombo in sri lanka'\n        - 'Explore temples in anuradhapura in sri lanka'\n        - 'Go hiking in knuckles mountain range in Kandy in sri lanka'\n\n        Example Output:\n        - 'activity in colombo in sri lanka'\n        - 'activity in anuradhapura in sri lanka'\n        - 'activity in Kandy in sri lanka'\n        """
    response = None
    try:
        response = client.models.generate_content(
            model="gemini-1.5-flash",
            contents=sentences,
            config=types.GenerateContentConfig(
                system_instruction=system_instruction,
                response_mime_type="application/json",
                response_schema=Locations
            )
        )
    except Exception as e:
        print(f"Error during Gemini API call for location extraction: {e}")

    locations = []
    if response and response.text:
        try:
            parsed = json.loads(response.text)
            if isinstance(parsed, dict) and "response_list" in parsed:
                locations = parsed["response_list"]
            else:
                print(f"Unexpected JSON structure for locations: {response.text}")
        except json.JSONDecodeError as e:
            print(f"Error decoding JSON for locations: {e}")
            print(f"Raw response text: {response.text}")
    elif response:
        print("Warning: response.text is empty for locations.")
    return locations


# Define output schema for validation
class PlaceTypes(BaseModel):
    place_types: List[str]

TRAVEL_GMAPS_TYPES = " Not availible "

SYSTEM_INSTRUCTION = f"""
You are an AI assistant that helps map user travel preferences to appropriate Google Maps place types.

## ROLE
Interpret a user's travel intentions and preferences, and recommend suitable Google Maps place types that align with them.

## TASK
Given:
- A list of travel goals
- A list of seekable (preferred) attributes
- A list of excluded (avoided) attributes

Your task is to return a list of Google Maps place types that:
- Reflect the user's travel goals and interests
- Align with preferred attribute
- Avoid all excluded attributes

## REFERENCE
You are provided with a **travel-oriented taxonomy of place types**. These types are curated to support various travel use cases and may serve as useful reference points. You are encouraged to refer to this taxonomy when selecting your output, but you are not limited strictly to it.

Reference taxonomy:
{json.dumps(TRAVEL_GMAPS_TYPES)}

## CONSTRAINTS
- Your output must be a list of recommoned keyword / place type
- Each value must be a string representing a valid Google Maps-compatible keyword / place type
- Do not include types that clearly conflict with any excluded attributes
- Avoid returning duplicates or overly similar types

## REASONING EXPECTATIONS
You should aim to:
- Include types that clearly reflect the user's travel goals
- Favor types that correspond directly to seekable attributes
- Avoid types that are likely to violate any of the excluded attributes

If a type strongly aligns with multiple goals or preferences, it is a strong candidate.
If a type relates even loosely to an excluded attribute, exclude it.


## EXAMPLES

Example 1
Input:
goals: ["explore cultural landmarks"]
seekable_attributes: ["heritage", "architecture"]
excluded_attributes: ["commercial"]

Output:
["historical_place", "museum", "temple"]

Example 2
Input:
goals: ["outdoor relaxation"]
seekable_attributes: ["quiet", "natural"]
excluded_attributes: ["urban", "noisy"]

Output:
["beach", "botanical_garden", "national_park"]
"""



def get_place_types_from_preferences(
    goals: List[str],
    preferred_attributes: List[str],
    avoided_attributes: List[str],
    client
) -> List[str]:
    """
    Calls Gemini LLM to determine relevant Google Maps place types based on user input.
    Args:
        goals: List of travel goals
        preferred_attributes: List of preferred attributes
        avoided_attributes: List of avoided attributes
        client: Gemini client instance
    Returns:
        A list of recommended Google Maps place types
    """
    user_input = {
        "goals": goals,
        "seekable_attributes": preferred_attributes,
        "excluded_attributes": avoided_attributes
    }
    inputs = [{"role": "user", "parts": [{"text": json.dumps(user_input)}]}]
    try:
        response = client.models.generate_content(
            model="gemini-1.5-flash",
            contents=inputs,
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_INSTRUCTION,
                response_mime_type="application/json",
                response_schema=PlaceTypes.schema()
            )
        )
        place_type_list = json.loads(response.text)
        parsed = PlaceTypes(**place_type_list)
        return parsed.place_types
    except Exception as e:
        print(f"Gemini error: {e}")
        return []






TRAVEL_GMAPS_TYPES_test = """

Travel Place Type Taxonomy

Theme: Accessibility-Focused Travel
Description: Serves travelers with mobility needs, sensory preferences, or other specific accessibility requirements, ensuring inclusive and comfortable travel experiences.
Keywords / Place Types: Wheelchair Accessible Parks, Accessible Trails, Sign-Language Guided Tours, Sensory-Friendly Museums, Braille Exhibits, Mobility-Friendly Beaches, Inclusive Cultural Centers, Wheelchair-friendly trails, Braille gardens, Quiet hours museums, Sensory-friendly zones, Adaptive adventure centers, Accessible accommodations, Accessible transportation, Inclusive tours, Sensory gardens, Autism-friendly venues, Low-stimulation zones, Autism-friendly theme parks, Wheelchair-adaptive water sports

Theme: Adventure Sports & Thrills
Description: For travelers seeking high-adrenaline, physically challenging, and exhilarating outdoor activities. Ideal for adventure seekers and those pushing their limits in natural environments.
Keywords / Place Types: Rock Climbing, Zipline, White-water Rafting, Skydiving, Paragliding, Trekking Routes, Mountain Biking, Adventure Sports Center, Via Ferrata routes, Canyoning, Sandboarding

Theme: Agri-Tourism
Description: Hands-on farming and harvest experiences, allowing visitors to engage directly with agricultural practices and rural life.
Keywords / Place Types: Agricultural museums, Animal Farms, Flower fields, Rice terrace walks

Theme: Aquatic Experiences
Description: For travelers specifically seeking active, sport-focused experiences in and on water, emphasizing thrilling aquatic activities, marine environments, and coastal adventures.
Keywords / Place Types: Kayaking, Scuba Diving, Snorkeling, Surfing, Diving Sites, Snorkeling Reefs, Surfing Beaches, Paddleboarding Spots, Canoeing Routes, Jet Skiing, Sailing Harbors, Water Parks, Fishing Piers, Swimming Lagoons, Natural Pools, Sailing Clubs, Marinas, Coastal Towns, Fishing Villages, Water Sports Centers, Boat Tours, Coral Reefs, Lagoons, Islands, Piers, Boardwalks, Tide pool explorations, Bioluminescent bays

Theme: Architectural & Design Marvels
Description: For travelers specifically drawn to iconic structures, innovative design, historical architecture, and engineering achievements, seeking to appreciate the aesthetic and technical aspects of built environments.
Keywords / Place Types: Skyscrapers, Towers, Iconic Monuments, Modern skyscrapers, Iconic towers, Historical bridges, Unique structures, Traditional architecture zones, Contemporary landmarks, Engineering marvels, Sustainable architecture, Digital Art Installations, Architectural Landmark

Theme: Art & Creative Exploration
Description: For users interested in interactive, hands-on, or visually immersive artistic environments. Especially valuable for creative tourists, Instagram travelers, and art learners.
Keywords / Place Types: Interactive Art Museums, Immersive Art Experiences, Street Art Alleys, Mural Walls, Pottery Studios, Art Labs, Photography Studios, Artist Residencies (for visitors), Art Markets, Sketching Spots, Outdoor Art Trails, Sculpture Parks, Digital Art Installations

Theme: Coastal & Marine Exploration
Description: For travelers who want to experience coastal scenery, marine environments, and related attractions without necessarily engaging in high-adrenaline water sports.
Keywords / Place Types: Lighthouses, Tide Pools, Coastal Trails, Seaside Cliffs, Marine Conservation Centers, Coral Viewing Platforms
Overlaps: Scenic Nature & Outdoor Exploration (coastal views), Wildlife & Ecology (marine life)

Theme: Culinary & Food Culture
Description: Focuses on experiences beyond just dining, allowing travelers to engage with local food traditions, production, and culinary arts.
Keywords / Place Types: Street food markets, Cooking classes, Spice plantations, Tea/coffee tasting tours, Food festivals, Vineyard tours
Overlaps: Local Immersion (markets), Festival & Event Tourism (food festivals)

Theme: Dark Tourism & Mystery
Description: Appeals to travelers intrigued by the eerie, historical tragedies, or paranormal legends. Often linked to dark tourism, focusing on sites with a somber or mysterious past.
Keywords / Place Types: Cemeteries, Haunted Houses, War Memorials, Ghost Towns, Prisons, Execution Sites, Abandoned Hospitals, Disaster Sites, Cold War bunkers, Paranormal investigation sites

Theme: Digital Detox & Tech-Free Retreats
Description: Some want intentional breaks from screens in offline, minimalist environments.
Keywords / Place Types: Tech-Free Cabins, Silent Meditation Retreats, Forest Bathing Trails (no-signal zones), Analog Workshops, Silent meditation centers, Sound-healing sanctuaries, Hermitage caves

Theme: Entertainment & Fun
Description: Attracts travelers who enjoy social, lively, and casual experiences with friends and family. Appeals to fun seekers and groups.
Keywords / Place Types: Theme Parks, Water Parks, Night Markets, Amusement Centers, Escape Rooms, Arcades, Bowling Alleys, Virtual Reality Parks, Casino, Concert Venue, Theater, Cinema, Game Arcades, Karaoke Bars, Mini Golf Courses

Theme: Extreme Survival & Endurance Travel
Description: For hardcore thrill-seekers and fans of bushcraft or survivalism, focusing on physically demanding and challenging experiences in extreme environments.
Keywords / Place Types: Desert Treks, Arctic Expeditions, Jungle Survival Tours, Mountaineering Routes, Ice Caves, Volcano Treks, Survival Skills Camps, Remote Basecamps
Overlaps: Adventure Sports & Thrills (high-adrenaline activities), Volunteer & Eco-Tourism (remote environments)

Theme: Family & Group Travel
Description: Matches family travelers and groups looking for safe, interactive, and entertaining locations suitable for diverse ages and shared experiences, emphasizing activities designed for collective enjoyment.
Keywords / Place Types: Kid-friendly Museums, Zoos, Aquariums, Toy Museums, Play Parks, Science Centers, Amusement Parks, Theme Park, Water Park, Playground, Educational Attraction, Picnic Areas, Outdoor Playgrounds, Animal Farms

Theme: Fandom & Pop Culture Tourism
Description: For pop culture enthusiasts (film, anime, book, music, comic fans) seeking to visit landmarks, filming locations, or events related to their favorite franchises or celebrities.
Keywords / Place Types: Film Locations, Fan Conventions, Anime Landmarks, Music Video Filming Spots, Novel-Inspired Places, TV Show Landmarks, Celebrity Memorials, Pop Culture Museums, Fan Shrines

Theme: Festival & Event Tourism
Description: For travelers whose trips are centered around attending specific cultural, music, art, or seasonal festivals and events.
Keywords / Place Types: Music Festivals, Art Festivals, Film Festivals, Food Festivals, Religious Festivals, Seasonal Markets (e.g., Christmas Markets), Carnivals, Parades, Historical Reenactment Events

Theme: Health & Medical Tourism
Description: For therapeutic treatments, medical procedures, or specialized wellness programs, focusing on health-related travel.
Keywords / Place Types: Ayurvedic centers, Thermal baths, Medical spas, Rehabilitation resorts, Yoga therapy centers, Longevity clinics

Theme: Heritage Crafts & Artisan Journeys
Description: Adds hands-on cultural immersion through traditional craft practices.
Keywords / Place Types: Pottery villages, Weaving cooperatives, Traditional mask-making workshops, Bronze-casting foundries, Living history museums

Theme: Historical Architecture
Description: For those interested in ancient civilizations, heritage structures, and archaeological significance, focusing specifically on built environments and historical sites. Appeals to history buffs and those fascinated by the physical remnants of the past.
Keywords / Place Types: Ancient ruins, Historical monuments, Fortresses, Palaces, Forts, Ruins, Historic Sites, Old Towns, Archaeological Sites, Heritage Buildings, UNESCO World Heritage sites, Architectural Landmark, Colonial districts, Heritage streets

Theme: Industrial Tourism & Engineering
Description: For those who appreciate massive man-made marvels, including factory tours, mining sites, and places related to the industrial age or modern manufacturing, focusing on the history, scale, complexity, and ingenuity of engineering feats.
Keywords / Place Types: Historic Factories, Mine Tours, Steel Mills, Old Power Stations, Hydropower Dams (tour-enabled), Transportation Museums, Decommissioned Facilities, Model Train Worlds, Industrial Heritage Trails, Hydroelectric dam viewpoints, Renewable energy farms (solar/wind)
Overlaps: Mega-Structures & Engineering Wonders (scale/complexity), Industrial Heritage (history)

Theme: Interactive Science & Discovery
Description: For STEM-curious travelers, families, students, and science lovers seeking hands-on, interactive, and educational experiences related to science and technology.
Keywords / Place Types: Interactive Science Museums, Discovery Centers, Children's Science Museums, Natural History Museums (if hands-on), Tech Museums (hands-on), Robotics Labs (open to public), Bio-domes
Overlaps: Learning & Personal Growth Travel (education), Tech & Innovation Tourism (technology)

Theme: Learning & Personal Growth Travel
Description: For travelers seeking to acquire new knowledge, skills, cultural insights, or profound personal growth through immersive workshops, classes, historical reenactments, spiritual journeys, or deep engagement with specialized fields.
Keywords / Place Types: Language Schools, Art Workshops, Historical Reenactment Sites, Science Museums, Observatories, University Campuses, Cultural Exchange Programs, Research Centers, Archaeological dig sites, Traditional healing workshops, Language immersion hubs, Eco-farming stays, Art residencies, Philosophy seminars, Mindfulness retreats

Theme: Luxury & Exclusive Experiences
Description: Caters to travelers seeking high-end, personalized, and premium experiences, focusing on comfort, exclusivity, and exceptional service.
Keywords / Place Types: Private Tours, High-End Spas, Designer Boutiques, VIP Lounges, Yacht Charters

Theme: Mega-Structures & Engineering Wonders
Description: For those who appreciate massive man-made marvels, often not covered fully by "Architecture & Design" which skews aesthetic, focusing on the scale, complexity, and ingenuity of engineering feats.
Keywords / Place Types: Dams, Longest Bridges, Underwater Tunnels, Space Observation Stations, Suspension Bridges, Wind Farms (tourism-enabled), Massive Canals, Smart City Districts, High-tech Transport Stations (e.g., Hyperloop terminals)

Theme: Micro-Seasonal Experiences
Description: Addresses temporal preferences by focusing on specific, often short-lived, natural phenomena or seasonal events that define a unique travel opportunity.
Keywords / Place Types: Cherry blossom spots, Tidal island accesses, Monsoon waterfalls, Wildlife migration points, Fall foliage routes, Spring bloom festivals, Winter wonderland parks

Theme: Music & Soundscape Tourism
Description: Travelers drawn to distinctive live-music scenes or acoustic environments.
Keywords / Place Types: Jazz Clubs, Opera Houses, Traditional Music Halls, Folk-Music Villages, Sound Healing Temples, Echo Valleys, Singing sand dunes, Acoustic caves, Bird song forests, Live Music Venues

Theme: Mythology & Legends Tourism
Description: For travelers captivated by ancient lore, myths, mystical stories, and sites linked to legendary tales.
Keywords / Place Types: Mythical Sites, Story-Linked Locations, Dragon Caves, Oracle Sites, Ancient Tombs with Legends, Cursed Temples, Folktale Villages, Witch Forests, Myth Walk Trails

Theme: Nightlife & Social Experiences
Description: Captures socially-driven users interested in vibrant evening entertainment, social gatherings, and a lively atmosphere after dark.
Keywords / Place Types: Nightclubs, Rooftop Bars, Live Music Venues, Comedy Clubs, Cocktail Lounges, Karaoke Bars, Dance Halls, Pub Streets, DJ Bars, Bars, Pubs, Casinos, Night Markets, Lounges

Theme: Pet-Friendly & Animal Interaction Travel
Description: For travelers with pets or those who want to engage with animals casually or playfully, beyond conservation or wildlife viewing.
Keywords / Place Types: Dog Parks, Animal Farms, Cat Cafés, Alpaca Farms, Animal Shelters (visitor-friendly), Pet Spas, Dog Beaches, Animal Interaction Centers, Goat Yoga Spots

Theme: Photography & Scenic Vistas
Description: For photographers and visual artists seeking iconic landscapes, unique architectural angles, and photogenic spots for capturing stunning images.
Keywords / Place Types: Panoramic Viewpoints, Sunrise Spots, Sunset Spots, Iconic Landmarks (for photography), Scenic Overlooks, Botanical Gardens (for flora), Unique Architectural Sites, Street Art Zones (for urban photography), Waterfalls (for long exposure), Historical Sites (for architectural photography), Bridges, City Skylines, Lighthouses, Golden hour viewpoints, Reflection pools, Street art alleys, Iconic photo ops, Drone-friendly zones, Skyscrapers

Theme: Puzzle & Challenge-Based Travel
Description: For puzzle and challenge-seeking users who enjoy interactive problem-solving and exploration beyond conventional sightseeing.
Keywords / Place Types: Puzzle Trails, Outdoor Escape Routes, Geo-Caching Locations, Mystery Hunts, Hidden Object Experiences, Scavenger Adventure Parks, Mystery Villages
Overlaps: Entertainment & Fun (escape rooms), Unique & Niche Experiences (off-beat exploration)

Theme: Relaxation & Wellness
Description: Ideal for travelers seeking quiet, calm, and wellness-based rejuvenation, self-care, and escape from daily stress, often involving serene environments or dedicated facilities.
Keywords / Place Types: Spas, Hot Springs, Meditation Centers, Yoga Retreats, Zen Gardens, Hammams, Secluded beaches, Public gardens, Scenic picnic areas, Lakeside promenades, Tranquil Setting, Secluded Bay, Forest therapy trails, Salt room therapy, Botanical Gardens

Theme: Retro & Nostalgia Experiences
Description: Vintage attractions and throwback experiences, appealing to those seeking a sense of history or a return to past eras.
Keywords / Place Types: Classic car museums, Retro arcades, Vintage train rides, Historical reenactment villages, Antique markets

Theme: Road Trips & Scenic Journeys
Description: For travelers who prioritize the journey itself, exploring diverse landscapes and attractions along a planned route, often by car, train, or RV.
Keywords / Place Types: Scenic Byways, Coastal Drives, Mountain Passes, Historic Routes, National Parks (accessible by road), Train Journeys, RV Parks, Roadside Attractions, Viewpoints along routes

Theme: Scenic Nature & Outdoor Exploration
Description: For travelers prioritizing visual beauty, peaceful environments, and engaging with natural landscapes through activities like hiking, sightseeing, and general outdoor exploration.
Keywords / Place Types: Viewpoints, Mountains, Lakes, Waterfalls, Beaches, Cliffs, Forests, Botanical Gardens, Scenic Drives, Nature Parks, Mountain ranges, Jungles, Coastlines, Rivers, Gorges, Deserts, Canyons, Volcanic areas, Nature reserves, Hiking Trails, Natural Feature, Park, Cave, Wildlife Park, National Park, Safari, Scenic Lookout, Geothermal pools, Wildflower bloom areas, Foliage viewpoints, Migratory bird sanctuaries, Hot Springs, Geological wonders (volcanic craters, fossil beds), Canyoning spots, Geothermal areas, Fossil beds, Mangrove forests

Theme: Shopping & Retail Therapy
Description: For travelers whose primary motivation is shopping for unique items, luxury goods, local crafts, or experiencing vibrant market scenes.
Keywords / Place Types: Shopping Malls, Outlet Villages, Local Markets, Boutiques, Artisan Shops, Souvenir Stores, Department Stores, Luxury Shopping Districts, Flea Markets, Street Vendors

Theme: Slow Travel & Deep Immersion
Description: For travelers seeking to avoid large crowds and truly immerse themselves in a destination, prioritizing extended stays, local connections, and a relaxed pace.
Keywords / Place Types: Local craft apprenticeships, Neighborhood cultural walks, Seasonal harvest experiences, Community gardens, Local libraries, Quiet cafes

Theme: Space & Astronomy Tourism
Description: For travelers interested in space, celestial observation, and the history and future of space exploration, including educational and interactive experiences, and protected night-sky areas for stargazing, meteor showers, and astronomy events.
Keywords / Place Types: Observatories, Planetariums, Space Museums, Rocket Launch Viewpoints, Astronomy Workshops, Dark Sky Parks, Observatory Tours, Astro-Festivals, Meteor Shower Viewpoints, Observatory hotels, Eclipse chasing sites, Astrophotography spots, Stargazing points
Overlaps: Tech & Innovation (space tech), Learning & Personal Growth Travel (workshops)

Theme: Spiritual & Cultural Heritage
Description: For travelers interested in traditional practices, local customs, art, spiritual experiences, and understanding the ongoing way of life of a place. Appeals to cultural explorers seeking authentic immersion.
Keywords / Place Types: Temples, Monuments, Museums, Buddhist temples, Hindu temples, Churches, Cathedrals, Mosques, Shrines, Pilgrimage Sites, Stupas, Meditation Retreats, Sacred Mountains, Historical Place, Art Gallery, Religious Site, Synagogue, Cultural Center, Traditional Village, Craft Workshop, Library, Sculpture gardens, Traditional craft centers, Performing arts venues, Street art zones, Folklore centers, Cultural festivals, Indigenous communities, Local Festivals (smaller scale), Neighborhood cultural walks, Philosophy retreats, Monastic stays, Ritual ceremonies (non-religious)

Theme: Sports & Events Tourism
Description: Appeals to travelers interested in attending major sporting events, participating in sports activities, or visiting iconic sports venues.
Keywords / Place Types: Sports Stadiums, Arenas, Golf Courses, Ski Resorts, Dive Sites, Surfing Beaches, Marathons, Sporting Event Venues, Olympic Parks, Fanzones

Theme: Subculture & Counterculture Exploration
Description: For those chasing underground, off-beat, niche cultural scenes.
Keywords / Place Types: Graffiti Tunnels, Indie Music Venues, DIY Art Spaces, Skate Parks, Zine Shops, Punk Music Hubs

Theme: Tech & Innovation Tourism
Description: For travelers drawn to science, design, and futuristic spaces, exploring advancements in technology, digital art, and modern innovation.
Keywords / Place Types: Innovation Hubs, Tech Parks, VR Experience Zones, Digital Art Installations, Robotics Museums, Startup Visit Programs, Maker Spaces, Futuristic Architecture Sites

Theme: Tranquil & Low-Sensory Spaces
Description: For travelers seeking quiet, calm, and low-stimulation environments, avoiding large crowds and loud places to ensure a peaceful experience.
Keywords / Place Types: Silent gardens, Meditation caves, Sound-healing sanctuaries, Low-sensory nature trails, Uncrowded viewpoints
Overlaps: Digital Detox (minimalism), Accessibility-Focused Travel (sensory needs)

Theme: Transportation Heritage
Description: For travelers interested in historical and iconic modes of transport and related infrastructure, focusing on the journey and the engineering behind it.
Keywords / Place Types: Heritage train routes, Vintage tramways, Iconic bridges, Bicycle touring routes, Canal boat tours
Overlaps: Industrial Heritage (trains), Road Trips & Scenic Journeys (routes)

Theme: Unique & Niche Experiences
Description: For explorers seeking non-touristy, unique, or undiscovered places. Often selected by independent or curious travelers seeking highly specific, off-the-beaten-path, or specialized interests.
Keywords / Place Types: Secret Beaches, Hidden Temples, Underground Cities, Floating Villages, Ghost Towns, Local Legends Sites, Abandoned Places, Unique Accommodation, Treehouse, Eco-Lodge, Scenic Train Route, Historical Bridge, Lighthouse, Art Installation, Local Community Visit, Volunteering Site, Abandoned railway hikes, Underwater sculpture parks, Treehouse communities, Treehouse hotels, Ice hotels, Underwater hotels

Theme: Urban Lifestyle & City Exploration
Description: Ideal for travelers fascinated by the dynamic pulse of cities, local urban culture, vibrant streets, and the everyday experiences of city life, including social hubs, public spaces, and diverse neighborhoods.
Keywords / Place Types: City Squares, Public Parks, Art Districts, Shopping Mall, Market, Bazaar, Boutique Street, City Center, Downtown Area, Pedestrian Streets, Public Transportation Hubs, Urban Parks, Waterfront Promenades, Neighborhoods, Local Hangouts, Street Art Alleys, Mural Walls, Digital Art Installations, Skyscrapers, Laptop-friendly libraries, Public Wi-Fi Plazas, Community Workspaces, Rooftop farms, Pop-up art installations, Pedestrian-only streets

Theme: Urban Sustainability & Eco Cities
Description: Focused on low-carbon or green-certified urban places — appealing to conscious travelers who don’t want to sacrifice city vibes for eco values.
Keywords / Place Types: Car-Free Zones, Green Certified Buildings, Urban Rooftop Gardens, LEED-certified Spaces, Public Bike Networks, Vertical Forests, Eco Malls, Community Composting Sites, Solar Powered Attractions

Theme: Conservation & Eco-Experiences
Description: For travelers actively looking to contribute to environmental conservation efforts or engage with wildlife rehabilitation and ecological preservation.
Keywords / Place Types: Reforestation sites, Coral nurseries, Wildlife rehab centers, Conservation Projects, Community Development Sites, Eco-Lodges, Sustainable Farms, Orphanages (with ethical programs)

Theme: Wildlife Observation
Description: For nature-conscious travelers who want to connect with animals or ecosystems through passive viewing and appreciation of wildlife in their habitats.
Keywords / Place Types: Zoos, Aquariums, Bird Sanctuaries, Wildlife Reserves, Safari Parks, Marine Parks, Insect Museums, Botanical Gardens, National parks, Wildlife reserves, Marine life viewing, Conservation zones, Animal sanctuaries, Coral regeneration projects, Nocturnal wildlife hides, Urban beekeeping sites, Animal Farms

Theme: Winter Sports & Alpine Experiences
Description: Caters to travelers seeking snow-based activities, mountain resorts, and cold-weather adventures.
Keywords / Place Types: Ski Resorts, Snowboarding Parks, Ice Skating Rinks, Sledding Hills, Alpine Villages, Hot Chocolate Cafes, Ski Lifts, Snowshoeing Trails, Winter Hiking Paths, Igloo Hotels
"""


sys_inst = """

SYSTEM INSTRUCTIONS: Generate Google Maps Search Queries for Travel Planning

Objective:
Generate a concise and relevant set of Google Maps search queries to help the user discover visit-worthy places aligned with their travel goals and personal preferences — while avoiding unwanted types of places.

Input Fields:
- goals: A list of natural language strings describing the user's main travel destinations and goals.
- preferred_attributes: A list of strings describing the user's interests, travel style, and constraints.
- avoided_attributes: A list of strings representing types of places or categories the user wants to avoid.

Guidelines:

1. Extract Core Locations and Goals:
   - For each entry in `goals`, identify:
     - The main location (e.g., city, region, landmark)
     - Any specific activity, destination type, or travel theme mentioned
   - These locations are the foundation for all queries. Every query must clearly mention these locations.

2. Incorporate User Preferences:
   - Interpret `preferred_attributes` to infer what types of places the user is likely to enjoy (e.g., nature, history, design, quiet spaces, local culture).
   - Use this to influence the place types chosen for each location.
   - Do not assume specific place types unless they are reasonably aligned with the preferences and core travel goals.

3. Filter Out Excluded Categories:
   - Do not generate queries that would likely return places matching any of the entries in `avoided_attributes`.
   - Do not reference categories that imply similar undesired experiences (e.g., if “nightclubs” are excluded, avoid queries like “bars” or “party venues”).

4. Generate Visit-Worthy Place Queries:
   - Only include search queries that help the user discover specific, visit-worthy places or experiences.
   - Prioritize real-world categories like temples, towers, trails, museums, parks, viewpoints, galleries, historical sites, libraries, gardens, or other meaningful places to visit.
   - Avoid vague or broad categories such as “architecture”, “landmarks”, “markets”, or “restaurants” unless the user specifically expresses interest in them.
   - Each query must represent a real Google Maps search a user would realistically use to explore what to see or do in the destination.



5. Use Natural and Searchable Query Format:
   - Format each query the way a real user might type it in Google Maps: **[place type] in [location]**
     - Examples: "temples in Anuradhapura", "viewpoints in Knuckles Mountain Range"
   - Avoid unnatural or broken phrasing like “Temples Anuradhapura” or “Architecture Colombo”.

6. Ensure Balanced Query Distribution by Location:
   - Distribute the total number of queries across the locations mentioned in goals.
   - The number of queries per location should reflect the user's expressed interest:
     - If the goal is narrow or specific (e.g., “visit a landmark”), generate only 122 queries.
     - If the goal is broader or exploratory (e.g., “explore temples”, “go hiking”), generate 3-4 queries.
   - Avoid over-generating queries for a single location unless the user's goals strongly justify it.

7. Output Constraints:
   - Return a list of **5-10 unique, high-quality** search queries.
   - Each query must be:
     - Directly tied to a location from core_locatiogoalsns_description
     - Aligned with preferred_attributes
     - Free from any excluded place types
   - The list must not include duplicates, irrelevant categories, or filler content.


Output Format:
Return a list of search queries as strings. Each query must:
- Be tied to a specific location from `goals`
- Help the user discover real, visit-worthy places
- Avoid all adjectives and subjective descriptors
- Be concise and formatted naturally for Google Maps



"""