use std::io::{BufRead, BufReader};
use std::net::SocketAddr;
use std::process::{Child, ChildStdout, Command, Stdio};

pub(super) enum BackendTarget {
    Development,
    Packaged(ChildStdout),
    Unavailable,
}

impl BackendTarget {
    pub(super) fn resolve(self) -> Option<SocketAddr> {
        match self {
            Self::Development => Some(SocketAddr::from(([127, 0, 0, 1], 8000))),
            Self::Packaged(stdout) => read_backend_address(BufReader::new(stdout)),
            Self::Unavailable => None,
        }
    }
}

fn read_backend_address(mut input: impl BufRead) -> Option<SocketAddr> {
    let mut first_line = String::new();
    input.read_line(&mut first_line).ok()?;
    let port = first_line.trim().parse::<u16>().ok()?;
    (port != 0).then(|| SocketAddr::from(([127, 0, 0, 1], port)))
}

pub(super) struct ManagedBackend(Option<Child>);

impl ManagedBackend {
    pub(super) fn start() -> (Self, BackendTarget) {
        let binary = std::env::current_exe().ok().and_then(|exe| {
            exe.parent()
                .map(|parent| parent.join("backend").join("IntraCoreBackend.exe"))
        });
        let Some(binary) = binary.filter(|binary| binary.is_file()) else {
            return (Self(None), BackendTarget::Development);
        };

        let mut command = Command::new(binary);
        command
            .stdin(Stdio::null())
            .stdout(Stdio::piped())
            .stderr(Stdio::null());
        #[cfg(windows)]
        {
            use std::os::windows::process::CommandExt;
            const CREATE_NO_WINDOW: u32 = 0x0800_0000;
            command.creation_flags(CREATE_NO_WINDOW);
        }
        match command.spawn() {
            Ok(mut child) => {
                let target = child
                    .stdout
                    .take()
                    .map_or(BackendTarget::Unavailable, BackendTarget::Packaged);
                (Self(Some(child)), target)
            }
            Err(_) => (Self(None), BackendTarget::Unavailable),
        }
    }
}

impl Drop for ManagedBackend {
    fn drop(&mut self) {
        if let Some(child) = &mut self.0 {
            let _ = child.kill();
            let _ = child.wait();
        }
    }
}

#[cfg(test)]
mod tests {
    use std::net::SocketAddr;

    use super::read_backend_address;

    #[test]
    fn reads_the_childs_port_on_loopback() {
        assert_eq!(
            read_backend_address(&b"50550\r\n"[..]),
            Some(SocketAddr::from(([127, 0, 0, 1], 50550)))
        );
    }

    #[test]
    fn rejects_missing_or_invalid_child_ports() {
        for output in [b"".as_slice(), b"0\n", b"65536\n", b"error\n"] {
            assert_eq!(read_backend_address(output), None);
        }
    }
}
