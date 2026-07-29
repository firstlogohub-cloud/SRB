(function($) {
    "use strict";
	document.addEventListener('DOMContentLoaded', function(){

    var today = new Date(),
        selectedDay,
        setDate,
        year = today.getFullYear(),
        month = today.getMonth(),
        day = today.getDate(),
        days = document.querySelectorAll('#calendar tbody td'),
        monthTag = ["January","February","March","April","May","June","July","August","September","October","November","December"];

    function Calendar(selector, options) {
        this.options = options;
        this.draw();
    }

    Calendar.prototype.draw = function() {
        this.getCookie('selected_day');
        this.getOptions();
        this.drawDays();
        var that = this,
            reset = document.getElementById('reset'),
            pre = document.getElementsByClassName('pre-button'),
            next = document.getElementsByClassName('next-button');

        if(pre.length > 0) pre[0].addEventListener('click', function(){that.preMonth(); });
        if(next.length > 0) next[0].addEventListener('click', function(){that.nextMonth(); });
        if(reset) reset.addEventListener('click', function(){that.reset(); });

        for(var i = 0; i < days.length; i++) {
            days[i].addEventListener('click', function(){that.clickDay(this); });
        }
    };

    Calendar.prototype.drawHeader = function(e) {
        var headDay = document.getElementsByClassName('head-day'),
            headMonth = document.getElementsByClassName('head-month');

        if(headDay.length > 0) {
            headDay[0].innerHTML = e || day;
        }
        if(headMonth.length > 0) {
            headMonth[0].innerHTML = monthTag[month] +" - " + year;
        }

        var selectedDate = e || day;
        var monthStr = String(month + 1).padStart(2, '0');
        var dayStr = String(selectedDate).padStart(2, '0');
        document.getElementById("date").value = year + '-' + monthStr + '-' + dayStr;
        $('.date_tag').html(
            '<div class="text-center summary-service-muted">' +
            dayStr + ' ' + monthTag[month] + ' ' + year +
            '</div>'
        );
    };

    Calendar.prototype.drawDays = function() {
        var startDay = new Date(year, month, 1).getDay(),
        nDays = new Date(year, month + 1, 0).getDate(),
        n = startDay,
        todayDate = new Date(today.getFullYear(), today.getMonth(), today.getDate());
        var headMonth = document.getElementsByClassName('head-month');
        if(headMonth.length > 0) {
            headMonth[0].innerHTML = monthTag[month] +" - " + year;
        }

        for(var k = 0; k < 42; k++) {
            days[k].innerHTML = '';
            days[k].id = '';
            days[k].className = '';
        }

        for(var i = 1; i <= nDays; i++) {
            days[n].innerHTML = i;
            n++;
        }

        for(var j = 0; j < 42; j++) {
            if(days[j].innerHTML === ""){
                days[j].id = "disabled";
            } else {
                var cellDate = new Date(year, month, parseInt(days[j].innerHTML));

                if(cellDate.toDateString() === todayDate.toDateString()) {
                    days[j].id = "today";
                }

                if(cellDate < todayDate) {
                    days[j].className = "gray disabled";
                    days[j].id = "disabled";
                }

                if(selectedDay && cellDate.toDateString() === selectedDay.toDateString()) {
                    days[j].className = "selected";
                    this.drawHeader(selectedDay.getDate());
                }
            }
        }
    };

    Calendar.prototype.clickDay = function(o) {
        if(o.className.includes('disabled') || o.id === 'disabled') {
            return;
        }

        var selected = document.getElementsByClassName("selected");
        if(selected.length > 0){
            selected[0].className = "";
        }

        o.className = "selected";
        var dayNum = parseInt(o.innerHTML);
        selectedDay = new Date(year, month, dayNum);
        this.drawHeader(dayNum);
        this.setCookie('selected_day', 1);
    };

    Calendar.prototype.preMonth = function() {
        if(month < 1){
            month = 11;
            year = year - 1;
        }else{
            month = month - 1;
        }
        this.drawDays();
    };

    Calendar.prototype.nextMonth = function() {
        if(month >= 11){
            month = 0;
            year = year + 1;
        }else{
            month = month + 1;
        }
        this.drawDays();
    };

    Calendar.prototype.getOptions = function() {
        if(this.options){
            var sets = this.options.split('-');
            setDate = new Date(parseInt(sets[0]), parseInt(sets[1])-1, parseInt(sets[2]));
            day = setDate.getDate();
            year = setDate.getFullYear();
            month = setDate.getMonth();
            selectedDay = setDate;
        }
    };

    Calendar.prototype.reset = function() {
        month = today.getMonth();
        year = today.getFullYear();
        day = today.getDate();
        selectedDay = new Date(year, month, day);
        this.options = undefined;
        this.drawDays();
    };

    Calendar.prototype.setCookie = function(name, expiredays){
        if(expiredays) {
            var date = new Date();
            date.setTime(date.getTime() + (expiredays*24*60*60*1000));
            var expires = "; expires=" +date.toGMTString();
        }else{
            var expires = "";
        }
        document.cookie = name + "=" + selectedDay + expires + "; path=/";
    };

    Calendar.prototype.getCookie = function(name) {
        if(document.cookie.length){
            var arrCookie  = document.cookie.split(';'),
                nameEQ = name + "=";
            for(var i = 0, cLen = arrCookie.length; i < cLen; i++) {
                var c = arrCookie[i];
                while (c.charAt(0)==' ') {
                    c = c.substring(1,c.length);
                }
                if (c.indexOf(nameEQ) === 0) {
                    // selectedDay =  new Date(c.substring(nameEQ.length, c.length));
                }
            }
        }
    };
    var calendar = new Calendar();


}, false);

})(jQuery);
