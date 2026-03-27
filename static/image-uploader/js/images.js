let currentPage = 1;

async function fetchImages(page = 1) {
    try {
        const res = await fetch(`/api/images?page=${page}`);
        const data = await res.json();

        const container = document.getElementById('images-container');

        if (data.items.length === 0) {
            container.innerHTML = '<p class="empty">No images uploaded.</p>';
            return;
        }

        let rows = data.items.map(img => `
    <tr>
        <td>
            <a href="/images/${img.filename}" target="_blank">
                ${img.filename}
            </a>
        </td>
        <td>${img.original_name}</td>
        <td>${img.size_kb}</td>
        <td>${img.upload_time}</td>
        <td>${img.file_type}</td>
        <td>
            <button class="delete-btn" onclick="deleteImage(${img.id})">
                <img src="/image-uploader/img/icon/delete.png" alt="delete">
            </button>
        </td>
    </tr>
`).join('');

        container.innerHTML = `
    <table>
        <thead>
            <tr>
                <th>File name</th>
                <th>Original title</th>
                <th>Size (КБ)</th>
                <th>Date</th>
                <th>Type</th>
                <th>Action</th>
            </tr>
        </thead>
        <tbody>${rows}</tbody>
    </table>
`;

        currentPage = data.pagination.page;

    } catch (err) {
        console.error('Помилка завантаження', err);
    }
}

async function deleteImage(id) {
    try {
        const res = await fetch(`/images/delete/${id}`, {
            method: 'DELETE'
        });

        const data = await res.json();

        if (data.success) {
            fetchImages(); // просто оновлюємо список
        }

    } catch (err) {
        console.error('Помилка видалення', err);
    }
}

fetchImages();