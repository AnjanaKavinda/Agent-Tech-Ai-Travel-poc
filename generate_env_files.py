import os



# Define the mapping of service -> .env content
env_data = {
    "chat-service": [
        "chat=your_api_key_here",
        "exp=your_api_key_here",
        "itin=your_api_key_here",
        "sum=your_api_key_here",
        "qry=your_api_key_here"
    ],
    "Mem0-service": [
        "mem0_gemini=your_api_key_here"
    ],
    "sightseeing-service": [
        "exp_generate=your_api_key_here",
        "exp_suggeet=your_api_key_here"
    ],
    "transport-service": [
        "API_KEY_1=your_api_key_here",
        "API_KEY_2=your_api_key_here",
        "API_KEY_3=your_api_key_here",
        "API_KEY_4=your_api_key_here",
        "API_KEY_5=your_api_key_here",
        "API_KEY_6=your_api_key_here"
    ]
}

# Get current working directory (root of project)
root_dir = os.getcwd()

for service, keys in env_data.items():
    service_path = os.path.join(root_dir, service)
    env_file_path = os.path.join(service_path, ".env")

    if os.path.isdir(service_path):
        with open(env_file_path, "w") as f:
            f.write("\n".join(keys) + "\n")
        print(f"✅ Created .env for {service}")
    else:
        print(f"⚠️ Skipped {service} (folder not found)")
