// Lagoon Diagnostics practice booking site (fictional company, no real bookings).
(function () {
  var TESTS = [
    { id: 'T01', name: 'Full Blood Count', category: 'Pathology', price: 8000, fasting: null },
    { id: 'T02', name: 'Fasting Blood Sugar', category: 'Pathology', price: 4000, fasting: 'Fast for 10-12 hours before your test' },
    { id: 'T03', name: 'Lipid Profile', category: 'Pathology', price: 12000, fasting: 'Fast for 10-12 hours before your test' },
    { id: 'T04', name: 'HbA1c', category: 'Pathology', price: 15000, fasting: null },
    { id: 'T07', name: 'Malaria Parasite', category: 'Pathology', price: 3000, fasting: null },
    { id: 'T09', name: 'Thyroid Function Panel', category: 'Pathology', price: 25000, fasting: null },
    { id: 'T12', name: 'Pelvic Ultrasound', category: 'Radiology', price: 20000, fasting: null },
    { id: 'T13', name: 'Abdominal Ultrasound', category: 'Radiology', price: 25000, fasting: 'Fast for 6-8 hours before your scan' },
    { id: 'T14', name: 'Chest X-ray', category: 'Radiology', price: 15000, fasting: null },
    { id: 'T18', name: 'ECG', category: 'Cardiology', price: 15000, fasting: null },
    { id: 'T20', name: 'Basic Wellness Package', category: 'Package', price: 35000, fasting: 'Fast for 10-12 hours before your test' },
    { id: 'T22', name: 'Diabetes Monitoring Package', category: 'Package', price: 25000, fasting: 'Fast for 10-12 hours before your test' }
  ];
  var HOME_OK = ['Pathology', 'Package']; // imaging and cardiology need a clinic visit

  var cart = [];
  var $ = function (id) { return document.getElementById(id); };
  var naira = function (n) { return '₦' + n.toLocaleString('en-NG'); };

  function renderTests() {
    var cat = $('category-filter').value;
    var list = $('test-list');
    list.innerHTML = '';
    TESTS.filter(function (t) { return cat === 'All' || t.category === cat; }).forEach(function (t) {
      var inCart = cart.some(function (c) { return c.id === t.id; });
      var card = document.createElement('article');
      card.className = 'test-card';
      card.innerHTML =
        '<span class="tag">' + t.category + '</span>' +
        '<h3>' + t.name + '</h3>' +
        '<span class="price">' + naira(t.price) + '</span>' +
        (t.fasting ? '<span class="fasting">Preparation: ' + t.fasting + '</span>' : '') +
        '<button type="button">' + (inCart ? 'Added' : 'Add to booking') + '</button>';
      var btn = card.querySelector('button');
      btn.disabled = inCart;
      btn.addEventListener('click', function () { addToCart(t); });
      list.appendChild(card);
    });
  }

  function addToCart(test) {
    cart.push(test);
    renderAll();
  }

  function removeFromCart(id) {
    cart = cart.filter(function (c) { return c.id !== id; });
    renderAll();
  }

  function renderCart() {
    var ul = $('cart-items');
    ul.innerHTML = '';
    cart.forEach(function (t) {
      var li = document.createElement('li');
      li.innerHTML = '<span>' + t.name + '</span><span>' + naira(t.price) +
        ' <button type="button" aria-label="Remove ' + t.name + '">✕</button></span>';
      li.querySelector('button').addEventListener('click', function () { removeFromCart(t.id); });
      ul.appendChild(li);
    });
    var total = cart.reduce(function (s, t) { return s + t.price; }, 0);
    $('cart-total').textContent = naira(total);
    $('cart-empty').hidden = cart.length > 0;
    $('booking-form').hidden = cart.length === 0;

    // Home collection only when every test can be collected at home.
    var homeOption = $('service-type').querySelector('option[value="home_collection"]');
    var homeAllowed = cart.every(function (t) { return HOME_OK.indexOf(t.category) !== -1; });
    homeOption.disabled = !homeAllowed;
    if (!homeAllowed && $('service-type').value === 'home_collection') $('service-type').value = 'in_clinic';

    var fasting = cart.filter(function (t) { return t.fasting; });
    $('prep-note').hidden = fasting.length === 0;
    if (fasting.length) {
      $('prep-note').textContent = 'Preparation needed: ' + fasting[0].fasting +
        '. We will send a reminder the day before your appointment.';
    }
  }

  function renderAll() {
    renderTests();
    renderCart();
  }

  function onSubmitBooking(e) {
    e.preventDefault();
    if (window.amplitude) window.amplitude.track('Booking Confirmed');
    var service = $('service-type').value === 'home_collection' ? 'home sample collection' : 'a clinic visit';
    $('confirmation-text').textContent = cart.length + ' test(s) booked for ' + service + ' on ' +
      $('appointment-date').value + ' at ' + $('appointment-time').value + '. Total ' + $('cart-total').textContent + '.';
    $('booking-form').hidden = true;
    $('confirmation').hidden = false;
  }

  function resetBooking() {
    cart = [];
    $('booking-form').reset();
    $('confirmation').hidden = true;
    setMinDate();
    renderAll();
  }

  function setMinDate() {
    var d = new Date();
    d.setDate(d.getDate() + 1);
    $('appointment-date').min = d.toISOString().slice(0, 10);
    $('appointment-date').value = d.toISOString().slice(0, 10);
  }

  $('category-filter').addEventListener('change', renderTests);
  $('booking-form').addEventListener('submit', onSubmitBooking);
  $('new-booking').addEventListener('click', resetBooking);
  setMinDate();
  renderAll();
})();
