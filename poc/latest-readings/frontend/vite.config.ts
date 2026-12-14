import { defineConfig } from "vite";

export default defineConfig({
    server: {
        host: "192.168.10.180",
        port: 5173,
        strictPort: true,
        allowedHosts: ["picard"],
        proxy: {
            "/api": {
                target: "http://192.168.10.180:8086"
            }
        }
    }
});
