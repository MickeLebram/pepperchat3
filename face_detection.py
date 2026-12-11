from collections import deque
import threading
import time
from typing import Deque, Optional, Tuple

# A facing observation counts for this long unless a newer one says otherwise. Bridges short
# detection dropouts; assumes observations keep arriving while a person is facing the robot
FACING_HOLD_SECONDS = .5


class FacingTimeline:
    def __init__(self):
        self.facing_observations: Deque[Tuple[float, bool]] = deque(maxlen=1000)
        self._lock = threading.Lock()
        self._cur_val = None

    def record_facing(self, facing:bool):
        with self._lock:
            self.facing_observations.append((time.time(), facing))

    def is_facing(self) -> bool:
        """Whether a person is facing the robot right now, with the same hold as facing_fraction."""
        now = time.time()
        return any(facing and now - observation_time <= FACING_HOLD_SECONDS
                   for observation_time, facing in list(self.facing_observations)[-20:])

    def get_facing_fraction(self, start_time:float, end_time:float, step:float = .1) -> Optional[float]:
        """Fraction of the time between start_time and end_time that a person was facing the robot.
        None if nothing has ever been observed, e.g. when no detector is running."""
        observations = list(self.facing_observations)
        if not observations or end_time <= start_time:
            return None
        # Only facing observations matter: a sample counts as facing if one was made within the hold time.
        # "Not facing" observations are ignored, so the hold also bridges dropouts that start with one
        facing_times = [observation_time for observation_time, facing in observations if facing]
        facing_samples = 0
        sample_count = 0
        i = -1 # Index of the latest facing observation at or before t
        t = start_time
        while t <= end_time:
            while i + 1 < len(facing_times) and facing_times[i + 1] <= t:
                i += 1
            if i >= 0 and t - facing_times[i] <= FACING_HOLD_SECONDS:
                facing_samples += 1
            sample_count += 1
            t += step
        return facing_samples / sample_count
facing_timeline = FacingTimeline()