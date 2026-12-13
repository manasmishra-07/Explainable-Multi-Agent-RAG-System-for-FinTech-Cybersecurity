from unittest.mock import Mock
import pytest
from scripts.run_frozen_v3 import retry_replace


def test_temporary_windows_lock_is_retried_without_changing_paths(monkeypatch):
    monkeypatch.setattr('scripts.run_frozen_v3.time.sleep',lambda _:None)
    replace=Mock(side_effect=[PermissionError('locked'),PermissionError('locked'),None])
    retry_replace(replace,'saved.tmp','saved.json')
    assert replace.call_count==3
    assert all(call.args==('saved.tmp','saved.json') for call in replace.call_args_list)


def test_persistent_lock_is_bounded_and_other_errors_propagate(monkeypatch):
    monkeypatch.setattr('scripts.run_frozen_v3.time.sleep',lambda _:None)
    replace=Mock(side_effect=PermissionError('locked'))
    with pytest.raises(PermissionError):retry_replace(replace,'a','b')
    assert replace.call_count==10
    replace=Mock(side_effect=FileNotFoundError('missing'))
    with pytest.raises(FileNotFoundError):retry_replace(replace,'a','b')
    assert replace.call_count==1
