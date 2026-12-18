// Открытие и закрытие меню на телефоне
const burger = document.getElementById('burger');
const nav = document.getElementById('nav');

if (burger !== null) {
  burger.onclick = function () {
    nav.classList.toggle('open');
  };
}