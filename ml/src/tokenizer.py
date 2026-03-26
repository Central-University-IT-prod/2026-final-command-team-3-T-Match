class CharTokenizer:
    def __init__(self):
        self.alphabet = (
            "abcdefghijklmnopqrstuvwxyz"
            "абвгдеёжзийклмнопрстуфхцчшщъыьэюя"
            "0123456789 *._/-&"
        )
        self.char2id = {c: i + 2 for i, c in enumerate(self.alphabet)}
        self.vocab_size = len(self.char2id) + 2  # 0: PAD, 1: UNK
        self.max_len = 35

    def encode(self, text):
        if not isinstance(text, str) or not text.strip():
            return [0] * self.max_len

        text = text.lower().strip()

        ids = [self.char2id.get(c, 1) for c in text[: self.max_len]]
        ids = ids + [0] * (self.max_len - len(ids))
        return ids
