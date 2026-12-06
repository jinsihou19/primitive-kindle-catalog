use primitive_app::{App, Change};
use primitive_ui::{back_button, header, menu_text, screen_rect, Canvas, Input, TextStyle};
use std::{fs, io, path::PathBuf};

const VERSION: &str = match option_env!("STORE_HELLO_VERSION") {
    Some(version) => version,
    None => env!("CARGO_PKG_VERSION"),
};

struct Hello {
    count: u32,
    data: PathBuf,
}

impl App for Hello {
    fn draw(&self, canvas: &mut Canvas) {
        let width = canvas.bounds().w;
        header(canvas, menu_text("Store Hello", "商店你好"), menu_text("Done", "完成"));
        canvas.text(screen_rect(width, 40, 470, 1184, 120),
            &format!("{}  {VERSION}", menu_text("Hello, Kindle", "你好，Kindle")),
            TextStyle::new(66).bold().center());
        canvas.text(screen_rect(width, 40, 620, 1184, 70), &self.count.to_string(),
            TextStyle::new(50).center());
        canvas.button(screen_rect(width, 412, 795, 440, 100),
            menu_text("Say hello", "打招呼"), true, false);
    }

    fn input(&mut self, input: Input) -> Change {
        let width = primitive_app::screen_size().0 as i32;
        match input {
            Input::Tap(x, y) if back_button(width).contains(x, y) => Change::Exit,
            Input::Tap(x, y) if screen_rect(width, 412, 795, 440, 100).contains(x, y) => {
                self.count = self.count.saturating_add(1);
                Change::Partial
            }
            _ => Change::None,
        }
    }

    fn save(&mut self) -> io::Result<()> {
        primitive_app::save(&self.data, self.count.to_string().as_bytes())
    }
}

fn main() -> Result<(), String> {
    let dir = std::env::var_os("PRIMITIVE_APP_DIR").map(PathBuf::from)
        .unwrap_or_else(|| PathBuf::from("/mnt/us/store-hello"));
    let data = dir.join("greetings.txt");
    let count = fs::read_to_string(&data).ok().and_then(|text| text.parse().ok()).unwrap_or(0);
    primitive_app::run(Hello { count, data }, &dir)
}
