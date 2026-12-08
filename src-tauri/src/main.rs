#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use std::sync::Mutex;
use tauri::api::process::{Command, CommandChild};
use tauri::{AppHandle, Manager, RunEvent};

struct BackendState(Mutex<Option<CommandChild>>);

fn stop_backend(app: &AppHandle) {
    if let Some(state) = app.try_state::<BackendState>() {
        if let Ok(mut child_guard) = state.0.lock() {
            if let Some(child) = child_guard.as_mut() {
                let _ = child.kill();
            }
            *child_guard = None;
        }
    }
}

fn main() {
    tauri::Builder::default()
        .manage(BackendState(Mutex::new(None)))
        .setup(|app| {
            let app_handle = app.handle();
            let (rx, child) = Command::new_sidecar("helx_backend")
                .expect("failed to configure HELX backend sidecar")
                .args(["--port", "8080", "--quiet"])
                .spawn()
                .expect("failed to launch HELX backend sidecar");

            {
                let state = app.state::<BackendState>();
                let mut guard = state.0.lock().expect("failed to lock backend state");
                *guard = Some(child);
            }

            tauri::async_runtime::spawn(async move {
                let mut receiver = rx;
                while let Some(event) = receiver.recv().await {
                    if let tauri::api::process::CommandEvent::Terminated(_) = event {
                        stop_backend(&app_handle);
                        break;
                    }
                }
            });

            Ok(())
        })
        .build(tauri::generate_context!())
        .expect("error while building HELX desktop app")
        .run(|app_handle, event| match event {
            RunEvent::ExitRequested { .. } | RunEvent::Exit => {
                stop_backend(&app_handle);
            }
            _ => {}
        });
}
