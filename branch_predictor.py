# branch_predictor.py

from typing import Dict, List, Tuple


class BaseBranchPredictor:
    """
    Abstract base class for branch predictors.
    Predictions are boolean:
    True  = taken
    False = not taken
    """

    def predict(self, pc: int) -> bool:
        raise NotImplementedError

    def update(self, pc: int, taken: bool):
        raise NotImplementedError


class AlwaysTakenPredictor(BaseBranchPredictor):
    """
    Always predicts that the branch will be taken.
    """

    def predict(self, pc: int) -> bool:
        return True

    def update(self, pc: int, taken: bool):
        # No internal state to update
        pass


class AlwaysNotTakenPredictor(BaseBranchPredictor):
    """
    Always predicts that the branch will not be taken.
    """

    def predict(self, pc: int) -> bool:
        return False

    def update(self, pc: int, taken: bool):
        # No internal state to update
        pass


class TwoBitSaturatingCounterPredictor(BaseBranchPredictor):
    """
    Classic 2-bit saturating counter predictor.
    We keep a small table indexed by PC (or some subset of its bits).
    States per counter:
        0: strongly not taken
        1: weakly not taken
        2: weakly taken
        3: strongly taken
    """

    def __init__(self, table_size: int = 256):
        self.table_size = table_size
        # pc_index -> counter value
        self.table: Dict[int, int] = {}

    def _index(self, pc: int) -> int:
        # Simple hashing: use lower bits
        return pc % self.table_size

    def predict(self, pc: int) -> bool:
        idx = self._index(pc)
        state = self.table.get(idx, 2)  # default = weakly taken
        # states 2 and 3 -> predict taken, 0 and 1 -> not taken
        return state >= 2

    def update(self, pc: int, taken: bool):
        idx = self._index(pc)
        state = self.table.get(idx, 2)  # default = weakly taken

        if taken:
            # move toward strongly taken (max 3)
            if state < 3:
                state += 1
        else:
            # move toward strongly not taken (min 0)
            if state > 0:
                state -= 1

        self.table[idx] = state


def evaluate_predictor(
    predictor: BaseBranchPredictor,
    trace: List[Tuple[int, bool]]
) -> float:
    """
    Evaluate a predictor on a given branch trace.
    :param predictor: branch predictor instance
    :param trace: list of (pc, taken) pairs
    :return: accuracy in [0, 1]
    """
    correct = 0
    total = 0

    for pc, actual_taken in trace:
        pred = predictor.predict(pc)
        if pred == actual_taken:
            correct += 1
        total += 1
        predictor.update(pc, actual_taken)

    return (correct / total) if total > 0 else 0.0
