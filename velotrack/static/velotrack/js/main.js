/* VeloTrack: подсветка строк таблиц и подсказки на страницах. */
document.addEventListener('DOMContentLoaded', function () {
    var rows = document.querySelectorAll('.data-table tbody tr');

    rows.forEach(function (row) {
        row.addEventListener('click', function (event) {
            if (event.target.tagName === 'A') {
                return;
            }
            var wasActive = row.classList.contains('is-highlighted');
            rows.forEach(function (other) {
                other.classList.remove('is-highlighted');
            });
            if (!wasActive) {
                row.classList.add('is-highlighted');
            }
        });

        row.title = 'Нажмите, чтобы выделить строку';
    });

    var tables = document.querySelectorAll('.data-table');
    tables.forEach(function (table) {
        var count = table.querySelectorAll('tbody tr').length;
        table.setAttribute('data-rows', count);
    });
});

/* VeloTrack: проверка доступности REST API из браузера. */
document.addEventListener('DOMContentLoaded', function () {
    var status = document.querySelector('[data-api-health]');
    if (!status) {
        return;
    }
    var value = status.querySelector('.api-status-value');
    var url = status.getAttribute('data-api-url') || '/api/v1/health/';

    fetch(url, {headers: {'Accept': 'application/json'}})
        .then(function (response) {
            return response.json().then(function (data) {
                return {ok: response.ok, data: data};
            });
        })
        .then(function (result) {
            value.textContent = result.ok ? 'доступен' : 'ошибка';
            status.classList.add(result.ok ? 'is-ok' : 'is-error');
        })
        .catch(function () {
            value.textContent = 'недоступен';
            status.classList.add('is-error');
        });
});
