# HR Management System

## :hammer_and_wrench: How the HR Management System directory works

Open Source, modern, and easy-to-use HR and Payroll Software for all organizations.
Based on [Frappe HR](https://frappe.io/hr)

Dokos HRMS offers over 13 different modules from Employee Management to Onboarding, Leaves, Payroll or Taxation.

> Warning: Some functionalities may not be applicable for all countries

![HRMS](hrms.png)

### Key Features

- Employee Management
- Employee Lifecycle
- Leave and Attendance
- Shift Management
- Expense Claims and Advances
- Hiring
- Performance Management
- Fleet Management
- Training
- Payroll
- Taxation
- Compensation
- Analytics

## :rocket: Dokos project

Dokos is a 100% open-source management software that is based on ERPNext.

It is distributed under the GPLv3 license.

The 100% web architecture of Dokos allows you to use it in a public cloud as well as in a private cloud.

You can install it on your own servers.

The Dodock framework on which Dokos is installed also allows the installation of other applications. You can thus develop your own customizations, host them on your server and make them evolve in parallel with Dokos, without modifying its source code.

## :books: Use and documentation

#### Installation and use :construction:

##### 1. Installation

1. [Install Dokos Cli and Dodock](https://doc.dokos.io/fr/getting-started).
2. [Install Dokos](https://gitlab.com/dokos/dokos).
3. Once Dokos is installed, add the HRMS application to your bench by running

    ```sh
    $ bench get-app hrms --branch <version branch>
    ```

> Example: If you want to use this application with Dokos v3, you should use branch `v3.x.x`  
> `$ bench get-app hrms --branch v3.x.x`

4. After that, you can install the hrms app on the required site by running
	```sh
	$ bench --site sitename install-app hrms
	```

##### 2. Documentation to set up HRMS : [HRMS documentation](https://doc.dokos.io/fr/human-resources)

##### 3. Access to the Dokos community: [Forum](https://community.dokos.io/)

#### How to contribute :rocket:

**Description of the process and the branches to use**

1. [Documentation](https://doc.dokos.io/dokos/hrms) - Extensive documentation for Dokos HR.
2. [User Forum](https://community.dokos.io/) - Engage with the community of ERPNext users and service providers.

1. Set up bench by following the [Installation Steps](https://frappeframework.com/docs/user/en/installation) and start the server and keep it running
	```sh
	$ bench start
	```
2. In a separate terminal window, run the following commands
	```sh
	$ bench new-site hrms.localhost
	$ bench get-app erpnext
	$ bench get-app hrms
	$ bench --site hrms.localhost install-app hrms
	$ bench --site hrms.localhost add-to-hosts
	```
3. You can access the site at `http://hrms.localhost:8080`

- The Linkedin page: [Dokos Linkedin](https://www.linkedin.com/company/dokos.io)

### :grey_question: Others informations

#### Website :card_index_dividers:

For details and documentation, see the website

[https://dokos.io](https://dokos.io)

## License

GNU GPL V3. (See [license.txt](license.txt) for more information).

The HRMS code is licensed as GNU General Public License (v3) and the copyright is owned by Frappe Technologies Pvt Ltd (Frappe), Dokos SAS and Contributors.

#### Publisher :pushpin:

Dokos SAS
