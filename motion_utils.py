from contextlib import contextmanager
from apidefs import api

@contextmanager
def no_autonomous_movement():
    """Turns breathing and background movement off, as they would move joints too. Restores them afterwards"""
    breath = {chain_end: api.ALMotion.getBreathEnabled(chain_end) for chain_end in ["Head", "LArm", "RArm", "Legs"]}
    background = api.ALBackgroundMovement.isEnabled()
    api.ALBackgroundMovement.setEnabled(False)
    api.ALMotion.setBreathEnabled("Body", False)
    awareness_active = not api.ALBasicAwareness.isAwarenessPaused()
    api.ALBasicAwareness.pauseAwareness()
    try:
        yield
    finally:
        for chain_end, enabled in breath.items():
            api.ALMotion.setBreathEnabled(chain_end, enabled)
        api.ALBackgroundMovement.setEnabled(background)
        if awareness_active:
            api.ALBasicAwareness.resumeAwareness()
