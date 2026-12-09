import faiss
from sentence_transformers import SentenceTransformer

grocery_items = [
    "Fresh red apples from Washington state",
    "Organic bananas, ripe and sweet",
    "Whole wheat bread loaf",
    "Low-fat milk, 1 gallon",
    "Free-range chicken eggs, dozen",
    "Cheddar cheese block",
    "Brown rice, 2 lb bag",
    "Extra virgin olive oil, 500ml",
    "Fresh spinach leaves, 1 bag",
    "Almond butter, creamy texture",
]

model = SentenceTransformer('all-MiniLM-L6-v2')

embeddings = model.encode(grocery_items).astype('float32')

dimension = embeddings.shape[1]
index = faiss.IndexFlatL2(dimension)
index.add(embeddings)

faiss.write_index(index, "faiss_grocery.index")
print("FAISS index created and saved as 'faiss_grocery.index'.")

loaded_index = faiss.read_index("faiss_grocery.index")
print("FAISS index loaded from 'faiss_grocery.index'.") 

query = "Looking for fresh fruits and vegetables"
query_vector = model.encode([query]).astype('float32')

k=5
distances, indices = loaded_index.search(query_vector, k)

for i, idx in enumerate(indices[0]):
    print(f"Result {i+1}: {grocery_items[idx]} (Distance: {distances[0][i]:.4f})")