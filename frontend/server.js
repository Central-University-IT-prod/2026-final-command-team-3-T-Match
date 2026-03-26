import express from "express";
import cors from "cors";
import bodyParser from "body-parser";
import path from "path";
import { fileURLToPath } from "url";

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

const app = express();
const port = 3000;

app.use(cors());
app.use(bodyParser.json());

// Раздаем статику
app.use(express.static(__dirname));

let users = [];

// --- Mock API endpoints ---
app.post("/api/v1/auth/register", (req, res) => {
  const { name, desc, photo } = req.body;
  const newUser = { id: users.length + 1, name, desc, photo };
  users.push(newUser);
  res.json({ success: true, user: newUser });
});

app.post("/api/v1/auth/login", (req, res) => {
  const { email } = req.body;
  res.json({ success: true, message: `Login successful for ${email}` });
});

// Если есть другие пути (например, для профиля)
app.get("/api/v1/users/me", (_req, res) => {
  res.json({
    name: "Тестовый Пользователь",
    age: 25,
    location: "Москва",
    desc: "Это тестовый профиль.",
  });
});

app.get("/api/profile", (_req, res) => {
  res.json({
    name: "Тестовый Пользователь",
    age: 25,
    location: "Москва",
    desc: "Это тестовый профиль.",
  });
});

// Роутинг SPA: перенаправляем неизвестные маршруты на index.html
app.use((req, res, next) => {
  if (req.method === 'GET' && !req.path.startsWith("/api/")) {
    res.sendFile(path.join(__dirname, "index.html"));
  } else {
    next();
  }
});

app.listen(port, () => {
  console.log(`Frontend helper server running at http://localhost:${port}`);
});

