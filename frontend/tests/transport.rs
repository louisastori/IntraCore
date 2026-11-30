use std::net::SocketAddr;
use std::time::Duration;

use futures_util::SinkExt;
use intracore_desktop::transport::WarehouseClient;
use tokio::io::{AsyncReadExt, AsyncWriteExt};
use tokio::net::TcpListener;
use tokio_tungstenite::accept_async;
use tokio_tungstenite::tungstenite::Message;

const EXAMPLE: &str = include_str!("../../contracts/examples/warehouse-snapshot-v1.json");

async fn serve_json(body: &'static str) -> SocketAddr {
    let listener = TcpListener::bind("127.0.0.1:0").await.expect("bind REST");
    let address = listener.local_addr().expect("local REST address");
    tokio::spawn(async move {
        let (mut stream, _) = listener.accept().await.expect("accept REST");
        let mut headers = Vec::new();
        let mut buffer = [0; 512];
        while !headers.ends_with(b"\r\n\r\n") {
            let read = stream.read(&mut buffer).await.expect("read request");
            assert!(read > 0, "complete HTTP headers");
            headers.extend_from_slice(&buffer[..read]);
        }
        assert!(headers.starts_with(b"GET /api/v1/snapshot HTTP/1.1"));
        let response = format!(
            "HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{body}",
            body.len()
        );
        stream
            .write_all(response.as_bytes())
            .await
            .expect("send JSON");
    });
    address
}

#[tokio::test]
async fn fetches_v1_snapshot_over_rest() {
    let client = WarehouseClient::new(serve_json(EXAMPLE).await).expect("HTTP client");
    let snapshot = client.fetch_snapshot().await.expect("valid REST snapshot");
    assert_eq!(snapshot.sites[0].id, "site-demo");
    assert_eq!(snapshot.vehicles.len(), 2);
}

#[tokio::test]
async fn rejects_unsupported_schema_over_rest() {
    let address = serve_json(r#"{"schema_version":"2","sites":[],"vehicles":[]}"#).await;
    let client = WarehouseClient::new(address).expect("HTTP client");
    let error = client.fetch_snapshot().await.expect_err("version rejected");
    assert!(error.is_decode());
}

#[tokio::test]
async fn reads_snapshot_and_normal_close_over_websocket() {
    let listener = TcpListener::bind("127.0.0.1:0").await.expect("bind WS");
    let client = WarehouseClient::new(listener.local_addr().expect("local WS address"))
        .expect("HTTP client");
    let server = tokio::spawn(async move {
        let (socket, _) = listener.accept().await.expect("accept WS");
        let mut stream = accept_async(socket).await.expect("handshake WS");
        stream
            .send(Message::Text(EXAMPLE.into()))
            .await
            .expect("send v1");
        stream.close(None).await.expect("close WS");
    });

    let mut stream = client.connect_stream().await.expect("connect WS");
    let snapshot = tokio::time::timeout(Duration::from_secs(3), stream.next_snapshot())
        .await
        .expect("reply timeout")
        .expect("valid WS snapshot")
        .expect("initial snapshot");
    assert_eq!(snapshot.vehicles[0].id, "chariot-1b-demo");
    assert!(
        stream
            .next_snapshot()
            .await
            .expect("normal close")
            .is_none()
    );
    server.await.expect("websocket test server");
}
