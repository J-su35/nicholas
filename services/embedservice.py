from langchain.embeddings.base import Embeddings
from transformers import AutoTokenizer, AutoModel
import torch
import torch.nn.functional as F

class Thai2VecEmbeddings(Embeddings):
    def __init__(self, model_name="BAAI/bge-m3", device=None, batch_size=32, use_fp16=True):
        if device is None:
            device = "cuda" if torch.cuda.is_available() else "cpu"
        self.device = torch.device(device)
        self.batch_size = batch_size
        self.use_fp16 = use_fp16 and (self.device.type == "cuda")

        print(f"🔧 Embedding model using: {self.device} (fp16={self.use_fp16})")

        self.tokenizer = AutoTokenizer.from_pretrained(model_name)
        self.model = AutoModel.from_pretrained(model_name).to(self.device)
        self.model.eval()

        # fp16 เพื่อเร่งบน GPU
        if self.use_fp16:
            self.model = self.model.half()

    @staticmethod
    def _mean_pooling(last_hidden_state, attention_mask):
        # last_hidden_state: [B, T, H], attention_mask: [B, T]
        mask = attention_mask.unsqueeze(-1).type_as(last_hidden_state)  # [B, T, 1]
        summed = (last_hidden_state * mask).sum(dim=1)                  # [B, H]
        counts = mask.sum(dim=1).clamp(min=1e-9)                        # [B, 1]
        return summed / counts

    def _encode_batch(self, texts):
        batch = self.tokenizer(
            texts,
            return_tensors="pt",
            padding=True,
            truncation=True,
            max_length=512,
        )
        batch = {k: v.to(self.device) for k, v in batch.items()}

        with torch.inference_mode():
            out = self.model(**batch)
            emb = self._mean_pooling(out.last_hidden_state, batch["attention_mask"])
            emb = F.normalize(emb, p=2, dim=1)  # สำคัญสำหรับ cosine search
        return emb.float().cpu().tolist()

    def embed_documents(self, texts):
        vectors = []
        for i in range(0, len(texts), self.batch_size):
            vectors.extend(self._encode_batch(texts[i:i+self.batch_size]))
        return vectors

    def embed_query(self, text):
        return self._encode_batch([text])[0]
