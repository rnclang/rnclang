//! An in-memory SSH experiment for design/answers.md. The server simulates a
//! program. It runs no command, opens no socket and accepts no external input.

use russh::keys::{PrivateKey, PublicKeyOrCertificate, ssh_key::private::Ed25519Keypair};
use russh::server::{self, Auth, ChannelOpenHandle, Session};
use russh::{Channel, ChannelId, ChannelMsg, Error, Pty, client};
use std::sync::Arc;
use std::sync::atomic::{AtomicUsize, Ordering};
use std::time::Duration;

const QUESTION: &[u8] = b"Color? ";
const REPLY: &[u8] = b"blue\n";
const MODES: &[(Pty, u32)] = &[(Pty::ECHO, 0), (Pty::ONLCR, 0)];

#[derive(Clone, Copy, Debug, PartialEq)]
enum Trial {
    RefuseTerminal,
    RefuseCommand,
    CloseBeforeConfirmation,
    CloseAfterReply,
    DisconnectAfterReply,
    AskAgain,
    Echo,
    NoQuestion,
}

struct Client(PublicKeyOrCertificate);

impl client::Handler for Client {
    type Error = Error;

    async fn check_server_key(&mut self, key: &PublicKeyOrCertificate) -> Result<bool, Error> {
        Ok(key == &self.0)
    }
}

#[derive(Default)]
struct Counts {
    commands: AtomicUsize,
    replies: AtomicUsize,
}

struct Server {
    trial: Trial,
    counts: Arc<Counts>,
    received: Vec<u8>,
}

impl server::Handler for Server {
    type Error = Error;

    async fn auth_none(&mut self, user: &str) -> Result<Auth, Error> {
        assert_eq!(user, "fixture");
        Ok(Auth::Accept)
    }

    async fn channel_open_session(
        &mut self,
        _: Channel<server::Msg>,
        reply: ChannelOpenHandle,
        _: &mut Session,
    ) -> Result<(), Error> {
        reply.accept().await;
        Ok(())
    }

    async fn pty_request(
        &mut self,
        id: ChannelId,
        term: &str,
        cols: u32,
        rows: u32,
        _: u32,
        _: u32,
        modes: &[(Pty, u32)],
        s: &mut Session,
    ) -> Result<(), Error> {
        assert_eq!((term, cols, rows), ("dumb", 80, 24));
        assert_eq!(modes, MODES);
        if self.trial == Trial::RefuseTerminal {
            return s.channel_failure(id);
        }
        s.channel_success(id)
    }

    async fn exec_request(
        &mut self,
        id: ChannelId,
        command: &[u8],
        s: &mut Session,
    ) -> Result<(), Error> {
        assert_eq!(command, b"fixture");
        self.counts.commands.fetch_add(1, Ordering::SeqCst);
        match self.trial {
            Trial::RefuseCommand => return s.channel_failure(id),
            Trial::CloseBeforeConfirmation => return s.close(id),
            _ => s.channel_success(id)?,
        }
        if self.trial == Trial::NoQuestion {
            return finish(s, id);
        }
        s.data(id, &b"Col"[..])?;
        s.data(id, &b"or? "[..])
    }

    async fn data(&mut self, id: ChannelId, data: &[u8], s: &mut Session) -> Result<(), Error> {
        self.received.extend_from_slice(data);
        assert!(REPLY.starts_with(&self.received));
        if self.received != REPLY {
            return Ok(());
        }
        self.counts.replies.fetch_add(1, Ordering::SeqCst);
        match self.trial {
            Trial::CloseAfterReply => s.close(id),
            Trial::DisconnectAfterReply => {
                s.disconnect(russh::Disconnect::ByApplication, "end of trial", "en")
            }
            Trial::AskAgain => s.data(id, QUESTION),
            Trial::Echo => {
                // A program can print its input whatever the terminal modes.
                s.data(id, &REPLY[..2])?;
                s.data(id, &REPLY[2..])?;
                finish(s, id)
            }
            _ => panic!("unexpected reply"),
        }
    }
}

fn finish(s: &mut Session, id: ChannelId) -> Result<(), Error> {
    s.eof(id)?;
    s.exit_status_request(id, 0)?;
    s.close(id)
}

#[derive(Debug, PartialEq)]
enum Outcome {
    NotStarted,
    Unknown,
    Repeated,
    Exited(u32),
}

// Only the state, counts and exit status leave this model. Data stays private
// from the first byte, even before a question matches.
async fn observe(mut channel: Channel<client::Msg>) -> Result<Outcome, Error> {
    channel
        .request_pty(true, "dumb", 80, 24, 0, 0, MODES)
        .await?;
    if !matches!(channel.wait().await, Some(ChannelMsg::Success)) {
        return Ok(Outcome::NotStarted);
    }
    channel.exec(true, "fixture").await?;
    match channel.wait().await {
        Some(ChannelMsg::Success) => {}
        Some(ChannelMsg::Failure) => return Ok(Outcome::NotStarted),
        _ => return Ok(Outcome::Unknown),
    }
    let mut line = Vec::new();
    let mut sent = false;
    let mut exit = None;
    let mut eof = false;
    while let Some(msg) = channel.wait().await {
        match msg {
            ChannelMsg::Data { data } if !eof && exit.is_none() => {
                for &byte in data.iter() {
                    if byte == b'\n' {
                        line.clear();
                    } else if line.len() < 4096 {
                        line.push(byte);
                    } else {
                        channel.close().await?;
                        return Ok(Outcome::Unknown);
                    }
                }
                if line == QUESTION {
                    if sent {
                        channel.close().await?;
                        return Ok(Outcome::Repeated);
                    }
                    sent = true;
                    line.clear();
                    channel.data_bytes(REPLY).await?;
                }
            }
            ChannelMsg::Eof => eof = true,
            ChannelMsg::ExitStatus { exit_status } => exit = Some(exit_status),
            ChannelMsg::Close => break,
            _ => {}
        }
    }
    Ok(exit.map_or(Outcome::Unknown, Outcome::Exited))
}

async fn run(trial: Trial) -> Result<(Outcome, usize, usize), Error> {
    let (a, b) = tokio::io::duplex(65536);
    let mut seed = [0; 32];
    ring::rand::SecureRandom::fill(&ring::rand::SystemRandom::new(), &mut seed).unwrap();
    let key = PrivateKey::from(Ed25519Keypair::from_seed(&seed));
    let client = Client(key.public_key().clone().into());
    let mut config = server::Config::default();
    config.keys.push(key);
    let counts = Arc::new(Counts::default());
    let server = Server {
        trial,
        counts: counts.clone(),
        received: Vec::new(),
    };
    let task = tokio::spawn(async move { server::run_stream(Arc::new(config), a, server).await });
    let mut connection =
        client::connect_stream(Arc::new(client::Config::default()), b, client).await?;
    let session = task.await.unwrap()?;
    assert!(connection.authenticate_none("fixture").await?.success());
    let outcome = observe(connection.channel_open_session().await?).await?;
    drop(session);
    Ok((
        outcome,
        counts.commands.load(Ordering::SeqCst),
        counts.replies.load(Ordering::SeqCst),
    ))
}

#[test]
fn conversations() {
    use Outcome::*;
    use Trial::*;
    let runtime = tokio::runtime::Builder::new_current_thread()
        .enable_time()
        .build()
        .unwrap();
    for (trial, expected) in [
        (RefuseTerminal, (NotStarted, 0, 0)),
        (RefuseCommand, (NotStarted, 1, 0)),
        (CloseBeforeConfirmation, (Unknown, 1, 0)),
        (CloseAfterReply, (Unknown, 1, 1)),
        (DisconnectAfterReply, (Unknown, 1, 1)),
        (AskAgain, (Repeated, 1, 1)),
        (Echo, (Exited(0), 1, 1)),
        (NoQuestion, (Exited(0), 1, 0)),
    ] {
        let got = runtime.block_on(async {
            tokio::time::timeout(Duration::from_secs(5), run(trial))
                .await
                .unwrap()
                .unwrap()
        });
        println!("{trial:?} {got:?}");
        assert_eq!(got, expected);
    }
}
