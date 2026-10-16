"""Strategy port used by the backtest.

The types live in the strategy package. These names keep the engine imports
stable.
"""

from app.domain.strategy.api import Decision, Protection, Strategy, StrategyContext

Context = StrategyContext

__all__ = ["Context", "Decision", "Protection", "Strategy"]
