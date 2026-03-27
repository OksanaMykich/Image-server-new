let currentPage = 1;

async function deleteImage(id) {
    console.log('DELETE ID:', id);

    try {
       const res = await fetch(`/images/delete/${id}`, {
    method: 'DELETE'
});

        console.log('STATUS:', res.status);

        const data = await res.json();
        console.log('RESPONSE:', data);

        if (data.success) {
            fetchImages(currentPage);
        }
    } catch (err) {
        console.error(err);
    }
}

async function fetchImages(page = 1) {
    try {
        const res = await fetch(`/api/images?page=${page}`);
        const data = await res.json();
        currentPage = data.pagination.page;

        const container = document.getElementById('images-container');
        const pagination = document.getElementById('pagination-container');

        if (data.items.length === 0) {
            container.innerHTML = '<p class="empty">No images uploaded.</p>';
            pagination.innerHTML = '';
            return;
        }

        // Формуємо таблицю
        let rows = data.items.map(img => `
            <tr>
                <td><a href="/images/${img.filename}" target="_blank">${img.filename}</a></td>
                <td>${img.original_name}</td>
                <td>${img.size_kb}</td>
                <td>${img.upload_time}</td>
                <td>${img.file_type}</td>
                <td>
                    <button onclick="deleteImage(${img.id})" class="delete-btn">
                             Видалити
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

        // Формуємо пагінацію
        let prevClass = data.pagination.page <= 1 ? 'disabled' : '';
let nextClass = data.pagination.page >= data.pagination.total_pages ? 'disabled' : '';

pagination.innerHTML = `
    <div class="pagination">
        <a href="#" class="page-btn ${prevClass}"
           onclick="event.preventDefault(); fetchImages(${data.pagination.page - 1})">
           Previous
        </a>

        <span>
            Page ${data.pagination.page} of ${data.pagination.total_pages}
        </span>

        <a href="#" class="page-btn ${nextClass}"
           onclick="event.preventDefault(); fetchImages(${data.pagination.page + 1})">
           Next
        </a>
    </div>
`;
    } catch (err) {
        console.error('Помилка завантаження зображень', err);
    }
}

// Ініціалізація на першій сторінці
fetchImages();