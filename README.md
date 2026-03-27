# 📸 SmartUploader — Image Management Service

SmartUploader is a lightweight image management service designed to handle file uploads, storage, and retrieval with a clean API and minimal dependencies.

The project demonstrates backend fundamentals such as file handling, database integration, and client-server communication without relying on heavy frameworks.

---

## 🚀 Key Features

* Image upload with validation (type & size)
* Persistent storage (filesystem + PostgreSQL)
* REST-style API for image management
* Paginated image listing
* Synchronized deletion (disk + database)
* Logging and error handling
* Dockerized environment

---

## 🏗 System Design

The application follows a simple client-server architecture:

* **Backend**: Python HTTP server (no frameworks)
* **Database**: PostgreSQL
* **Storage**: Local filesystem
* **Frontend**: Vanilla JavaScript + HTML/CSS
* **Deployment**: Docker + Nginx

---

## 🔧 Core Functionality

### Upload Flow

1. Client sends `multipart/form-data`
2. Server validates:

   * file type
   * file size (≤ 5MB)
   * image integrity (Pillow)
3. File is stored on disk
4. Metadata is saved in PostgreSQL
5. Response returns image URL

---

### Image Listing

* Data fetched via `/api/images`
* Supports pagination
* Sorted by upload time (DESC)

---

### Delete Flow

1. Request sent via API
2. Image is removed from disk
3. Corresponding DB record is deleted
4. UI updates dynamically without reload

---

## 📊 API Overview

| Method | Endpoint             | Description  |
| ------ | -------------------- | ------------ |
| GET    | `/api/images?page=1` | List images  |
| POST   | `/upload`            | Upload image |
| POST   | `/delete/{id}`       | Delete image |

---

## ⚙️ Technical Highlights

* Manual HTTP handling via `BaseHTTPRequestHandler`
* Safe file operations (path validation)
* Database transaction handling (commit / rollback)
* Pagination logic implemented on backend
* Clean separation of frontend and backend
* Stateless API design

---

## 🧪 Validation & Security

* File type restriction (`jpg`, `png`, `gif`)
* Max file size limit (5MB)
* Image verification using Pillow
* Protection against path traversal
* Controlled static file serving

---

## 📦 Deployment

### Docker

```bash
docker-compose up --build
```

---

## 🧠 What This Project Demonstrates

* Backend development fundamentals without frameworks
* Working with files and binary data
* SQL database integration
* REST API design
* Debugging real-world issues (sync, pagination, UI state)

---

## 💼 Experience Summary (for CV / LinkedIn)

**Developed an image upload and management service using Python and PostgreSQL**

* Implemented a custom HTTP server without frameworks
* Designed and built RESTful API endpoints for file operations
* Developed file validation and secure storage mechanisms
* Integrated PostgreSQL for metadata persistence
* Built dynamic frontend using vanilla JavaScript
* Implemented pagination and real-time UI updates
* Containerized application using Docker

---

## 👩‍💻 Author

Developed as part of hands-on practice in backend and full-stack development.

---
