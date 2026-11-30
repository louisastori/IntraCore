from intracore.portable import bind_local_socket


def test_portable_backend_can_reserve_two_distinct_loopback_ports() -> None:
    with bind_local_socket() as first, bind_local_socket() as second:
        first_host, first_port = first.getsockname()
        second_host, second_port = second.getsockname()
        assert first_host == second_host == "127.0.0.1"
        assert first_port > 0 and second_port > 0
        assert first_port != second_port
