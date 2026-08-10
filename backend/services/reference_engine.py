import uuid


class ReferenceEngine:
    @staticmethod
    def generate():
        return str(uuid.uuid4()).replace("-", "").upper()[:20]
