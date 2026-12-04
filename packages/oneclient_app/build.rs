fn main() {
    #[cfg(windows)]
    {
        let mut res = winresource::WindowsResource::new();
        res.set_icon("icons/icon.ico");

        let version = env!("CARGO_PKG_VERSION");
        res.set("CompanyName", "Blackpill");
        res.set("ProductName", "Blackpill");
        res.set("FileDescription", "Blackpill");
        res.set("LegalCopyright", "© 2026 Blackpill. Based on OneClient © Polyfrost (GPL-3.0)");
        res.set("OriginalFilename", "blackpill.exe");
        res.set("InternalName", "blackpill");
        res.set("FileVersion", version);
        res.set("ProductVersion", version);

        res.compile()
            .expect("failed to embed Windows icon resource");
    }
}
