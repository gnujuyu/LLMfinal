"""Optional local multilingual sentence embeddings."""

from functools import lru_cache


@lru_cache(maxsize=1)
def model():
    try:
        import torch
        from transformers import AutoModel, AutoTokenizer

        torch.set_num_threads(min(4, torch.get_num_threads()))
        name = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
        tokenizer = AutoTokenizer.from_pretrained(name, local_files_only=True)
        encoder = AutoModel.from_pretrained(name, local_files_only=True).eval()
        return torch, tokenizer, encoder
    except (ImportError, OSError, RuntimeError, ValueError):
        return None


@lru_cache(maxsize=1024)
def embedding(text):
    components = model()
    if components is None or not text.strip():
        return None
    torch, tokenizer, encoder = components
    inputs = tokenizer(text, return_tensors="pt", truncation=True, max_length=128)
    with torch.inference_mode():
        tokens = encoder(**inputs).last_hidden_state
        mask = inputs["attention_mask"].unsqueeze(-1)
        return torch.nn.functional.normalize((tokens * mask).sum(1), dim=1).squeeze(0)


def similar_phrase(query_vector, phrases):
    best_score, best_phrase = 0.50, ""
    for phrase in dict.fromkeys(phrase.strip() for phrase in phrases if phrase.strip()):
        vector = embedding(phrase)
        if vector is not None and (score := float(query_vector @ vector)) > best_score:
            best_score, best_phrase = score, phrase
    return best_phrase
