from unittest.mock import Mock

from sqlalchemy.exc import OperationalError

from app.services import status_service
from app.services.status_service import StatusService


def test_disconnected_database_does_not_query_prices(monkeypatch):
    monkeypatch.setattr(status_service, 'check_database_connection', lambda: False)
    service = StatusService(Mock())
    service.price_record_repository = Mock()
    status = service.get_status()
    assert status.databaseStatus == 'disconnected'
    assert status.lastPriceUpdate is None
    service.price_record_repository.get_latest_recorded_at.assert_not_called()


def test_database_loss_during_price_query_returns_disconnected(monkeypatch):
    monkeypatch.setattr(status_service, 'check_database_connection', lambda: True)
    service = StatusService(Mock())
    service.price_record_repository = Mock()
    service.price_record_repository.get_latest_recorded_at.side_effect = OperationalError('query', {}, Exception())
    status = service.get_status()
    assert status.databaseStatus == 'disconnected'
    assert status.lastPriceUpdate is None
    service.price_record_repository.db.rollback.assert_called_once()
