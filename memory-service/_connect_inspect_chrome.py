import chromadb

client = chromadb.PersistentClient(path="db")
collection = client.get_collection("test")


# Try fetching just 1 item
results = collection.get()

# Print the whole structure
print(results)


target_user_id = "0745"
target_run_id = "car" # thread id

metadatas = results.get("metadatas", [])

filtered_data = [
    item["data"]
    for item in metadatas
    if item.get("user_id") == target_user_id and item.get("run_id") == target_run_id
]

print(filtered_data)
