import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import single


def test_second_instance_is_refused_until_released():
    name = f"Local\\PontajTest-{uuid.uuid4().hex}"
    assert single.acquire(name) is True
    assert single.acquire(name) is False      # a doua instanță cu același nume
    other = f"Local\\PontajTest-{uuid.uuid4().hex}"
    assert single.acquire(other) is True      # alt folder de date = altă instanță permisă
    single.release(name)
    single.release(other)
    assert single.acquire(name) is True       # după închidere se poate porni din nou
    single.release(name)
