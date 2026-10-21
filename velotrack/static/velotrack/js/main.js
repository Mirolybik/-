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
