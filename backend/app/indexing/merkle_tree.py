import hashlib
import json


class MerkleTree:

    def __init__(self, file_hashes: dict[str, str]):

        self.file_hashes = dict(sorted(file_hashes.items()))
        self.levels = self.build_tree()

    @staticmethod
    def hash_data(data: str) -> str:

        return hashlib.sha256(data.encode("utf-8")).hexdigest()

    def build_tree(self) -> list[list[str]]:

        # Include file identity in each leaf hash
        leaves = [
            self.hash_data(
                "leaf:" + json.dumps([path, content_hash])
            )
            for path, content_hash in self.file_hashes.items()
        ]

        if not leaves:
            return []

        levels = [leaves]

        while len(levels[-1]) > 1:

            current = levels[-1]
            parents = []

            for i in range(0, len(current), 2):

                left = current[i]

                # Duplicate the last hash for odd levels
                right = (
                    current[i + 1]
                    if i + 1 < len(current)
                    else left
                )

                parent = self.hash_data(
                    "node:" + left + right
                )

                parents.append(parent)

            levels.append(parents)

        return levels

    @property
    def root_hash(self) -> str:

        if not self.levels:
            return self.hash_data("empty")

        # Include the file count in the fingerprint
        return self.hash_data(
            f"root:{len(self.file_hashes)}:{self.levels[-1][0]}"
        )