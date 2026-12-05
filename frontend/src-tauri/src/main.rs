// Prevents additional console window on Windows in release
#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use std::sync::Mutex;
use tauri::Manager;

struct BackendProcess(Mutex<Option<std::process::Child>>);

impl Drop for BackendProcess {
    fn drop(&mut self) {
        if let Ok(mut guard) = self.0.lock() {
            if let Some(mut child) = guard.take() {
                let _ = child.kill();
            }
        }
    }
}

/// Copy the backend's output into the log, line by line. A line that isn't UTF-8 is written with "�" for the bytes
/// it can't read: `lines()` stopped at the first such line, and the log stayed empty from there on (Windows, ñ).
#[cfg_attr(debug_assertions, allow(dead_code))]   // only built apps start the backend
fn copy_log_lines(source: impl std::io::Read, mut log: Option<std::fs::File>) {
    use std::io::{BufRead, BufReader, Write};
    let mut reader = BufReader::new(source);
    let mut buf = Vec::new();
    loop {
        buf.clear();
        match reader.read_until(b'\n', &mut buf) {
            Ok(0) | Err(_) => break,
            Ok(_) => {
                let line = String::from_utf8_lossy(&buf);
                let line = line.trim_end_matches(['\r', '\n']);
                eprintln!("[backend] {}", line);
                if let Some(ref mut f) = log {
                    let _ = writeln!(f, "{}", line);
                    let _ = f.flush();
                }
            }
        }
    }
}

fn stop_backend_now(app: &tauri::AppHandle) {
    // Kill the managed backend child process
    if let Ok(mut guard) = app.state::<BackendProcess>().0.lock() {
        if let Some(mut child) = guard.take() {
            let _ = child.kill();
            let _ = child.wait(); // reap zombie so OS fully releases the port
        }
    }
    // Belt-and-suspenders: taskkill by name covers the case where Drop
    // didn't run (e.g. force-killed by an installer update).
    #[cfg(target_os = "windows")]
    let _ = std::process::Command::new("taskkill")
        .args(["/F", "/IM", "backend.exe"])
        .output();
    #[cfg(not(target_os = "windows"))]
    let _ = std::process::Command::new("sh")
        .args(["-c", "lsof -ti:8001 | xargs kill -9 2>/dev/null || true"])
        .status();
}

/// Before an update installs: the running backend's files would stay locked on Windows.
#[tauri::command]
fn stop_backend(app: tauri::AppHandle) {
    stop_backend_now(&app);
}

fn main() {
    tauri::Builder::default()
        .plugin(tauri_plugin_shell::init())
        .plugin(tauri_plugin_dialog::init())
        .plugin(tauri_plugin_updater::Builder::new().build())
        .plugin(tauri_plugin_process::init())
        .invoke_handler(tauri::generate_handler![stop_backend])
        .manage(BackendProcess(Mutex::new(None)))
        .setup(|app| {
            // The window in front and active: after the restart of an update it stayed behind other windows (macOS),
            // so it looked as if nothing happened
            if let Some(window) = app.get_webview_window("main") {
                let _ = window.unminimize();
                let _ = window.show();
                let _ = window.set_focus();
            }

            // In debug/dev mode there is no bundled sidecar binary —
            // rely on the manually-started FastAPI backend instead.
            #[cfg(not(debug_assertions))]
            {
                // Kill any stale backend process from a previous version/session.
                // On Windows, kill by name (reliable) then give the OS a moment to
                // release the port before we try to bind it again.
                #[cfg(target_os = "windows")]
                {
                    let _ = std::process::Command::new("taskkill")
                        .args(["/F", "/IM", "backend.exe"])
                        .output(); // output() waits for taskkill to finish
                    std::thread::sleep(std::time::Duration::from_millis(500));
                }
                #[cfg(not(target_os = "windows"))]
                let _ = std::process::Command::new("sh")
                    .args(["-c", "lsof -ti:8001 | xargs kill -9 2>/dev/null || true"])
                    .status();

                // Resolve log path
                let log_dir = app.path().app_log_dir()
                    .unwrap_or_else(|_| std::path::PathBuf::from("/tmp"));
                let _ = std::fs::create_dir_all(&log_dir);
                let log_path = log_dir.join("backend.log");

                eprintln!("[tauri] Backend log → {}", log_path.display());

                // Resolve the onedir backend binary from Resources
                let resource_dir = app.path().resource_dir()
                    .expect("resource dir not found");
                // Tauri copies resources/backend/**/* preserving the path relative to src-tauri,
                // so the binary ends up at Contents/Resources/resources/backend/backend
                #[cfg(target_os = "windows")]
                let backend_bin = resource_dir.join("resources").join("backend").join("backend.exe");
                #[cfg(not(target_os = "windows"))]
                let backend_bin = resource_dir.join("resources").join("backend").join("backend");

                eprintln!("[tauri] Launching backend: {}", backend_bin.display());

                #[cfg(target_os = "windows")]
                use std::os::windows::process::CommandExt;

                let mut cmd = std::process::Command::new(&backend_bin);
                // The backend reports this in /api/health; the start screen compares it with the app's own
                // version, so a backend left over from an older version is noticed.
                cmd.env("ULTRASTAR_APP_VERSION", app.package_info().version.to_string());
                // Output as UTF-8 on Windows too (the backend also sets it itself, utils/process_guard.py)
                cmd.env("PYTHONIOENCODING", "utf-8:replace");
                cmd.stdout(std::process::Stdio::piped())
                   .stderr(std::process::Stdio::piped());
                #[cfg(target_os = "windows")]
                cmd.creation_flags(0x08000000); // CREATE_NO_WINDOW — suppress console popup
                let mut child = cmd.spawn()
                    .expect("Failed to spawn backend process");

                // Stream stdout+stderr to log file in background thread
                let stdout = child.stdout.take();
                let stderr = child.stderr.take();
                let log_path_clone = log_path.clone();

                std::thread::spawn(move || {
                    use std::io::Write;
                    let mut log_file = std::fs::OpenOptions::new()
                        .create(true).append(true).open(&log_path_clone)
                        .ok();

                    if let Some(ref mut f) = log_file {
                        let ts = std::time::SystemTime::now()
                            .duration_since(std::time::UNIX_EPOCH)
                            .map(|d| d.as_secs()).unwrap_or(0);
                        let _ = writeln!(f, "\n--- sidecar start (t={ts}) ---");
                    }

                    // stderr on its own thread, stdout on this one
                    if let Some(err) = stderr {
                        let log_err = std::fs::OpenOptions::new()
                            .create(true).append(true).open(&log_path_clone)
                            .ok();
                        std::thread::spawn(move || copy_log_lines(err, log_err));
                    }

                    if let Some(out) = stdout {
                        copy_log_lines(out, log_file);
                    }
                });

                *app.state::<BackendProcess>().0.lock().unwrap() = Some(child);
            }

            Ok(())
        })
        .on_window_event(|window, event| {
            if let tauri::WindowEvent::Destroyed = event {
                stop_backend_now(window.app_handle());
            }
        })
        .run(tauri::generate_context!())
        .expect("error while running tauri application");
}


#[cfg(test)]
mod tests {
    use super::copy_log_lines;

    #[test]
    fn a_line_that_is_not_utf8_does_not_stop_the_log() {
        let path = std::env::temp_dir().join(format!("copy_log_lines_{}.log", std::process::id()));
        let file = std::fs::File::create(&path).unwrap();
        // "Daños" in cp1252 (ñ = 0xF1, not UTF-8), then a normal line with "→"
        let output: &[u8] = b"[UPLOAD] Tarde (Sin Da\xf1os)\r\n[ALIGN] a \xe2\x86\x92 b\n";
        copy_log_lines(output, Some(file));
        let log = std::fs::read_to_string(&path).unwrap();
        let _ = std::fs::remove_file(&path);
        assert_eq!(log, "[UPLOAD] Tarde (Sin Da\u{FFFD}os)\n[ALIGN] a \u{2192} b\n");
    }
}
