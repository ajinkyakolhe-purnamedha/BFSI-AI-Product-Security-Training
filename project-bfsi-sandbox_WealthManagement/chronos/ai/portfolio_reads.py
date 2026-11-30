"""The two read-only operations shared by direct and MCP portfolio tools."""

import json
from dataclasses import dataclass

from sqlalchemy.orm import Session

from chronos.business_portfolio_history import read_recorded_portfolio_values
from chronos.business_portfolio_valuation import build_current_portfolio_snapshot
from chronos.storage_sqlite_tables_and_sessions import Account


@dataclass(frozen=True)
class PortfolioReads:
    db: Session
    account: Account

    def read_my_portfolio(self) -> str:
        """Read my current dated cash, holdings, allocation and total portfolio value."""
        return build_current_portfolio_snapshot(self.db, self.account).model_dump_json()

    def read_my_value_history(self) -> str:
        """Read my last five saved portfolio values and their Python-calculated value change."""
        history = read_recorded_portfolio_values(self.db, self.account)[-5:]
        value_change = history[-1].total_value - history[0].total_value if history else None
        return json.dumps({
            "observations": [point.model_dump(mode="json") for point in history],
            "change_between_first_and_last_returned_value": value_change,
        })


PORTFOLIO_READS = {
    operation.__name__: operation
    for operation in (PortfolioReads.read_my_portfolio, PortfolioReads.read_my_value_history)
}
